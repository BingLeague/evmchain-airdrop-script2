"""
BNB链交互模块 - 处理Web3连接、代币发送、交易确认等功能
"""
import time
import logging
from typing import Optional, Dict, Any
from web3 import Web3
from web3.exceptions import TransactionNotFound, TimeExhausted
from eth_account import Account
from config import Config

logger = logging.getLogger(__name__)

class BlockchainManager:
    def __init__(self):
        self.config = Config()
        self.w3 = None
        self.account = None
        self.token_contract = None
        self.current_rpc_index = 0
        
    def initialize(self) -> bool:
        """初始化区块链连接"""
        try:
            # 验证私钥
            if not self.config.SENDER_PRIVATE_KEY:
                logger.error("未配置发送账号私钥")
                return False
            
            # 创建账号对象
            self.account = Account.from_key(self.config.SENDER_PRIVATE_KEY)
            logger.info(f"发送账号地址: {self.account.address}")
            
            # 连接RPC节点
            if not self._connect_to_rpc():
                return False
            
            # 初始化代币合约
            if not self._initialize_token_contract():
                return False
            
            logger.info("区块链连接初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"区块链初始化失败: {e}")
            return False
    
    def _connect_to_rpc(self) -> bool:
        """连接到RPC节点"""
        for i, rpc_url in enumerate(self.config.RPC_NODES):
            try:
                self.w3 = Web3(Web3.HTTPProvider(rpc_url))
                
                # 测试连接
                if self.w3.is_connected():
                    logger.info(f"成功连接到RPC节点 {i+1}: {rpc_url}")
                    self.current_rpc_index = i
                    return True
                else:
                    logger.warning(f"RPC节点 {i+1} 连接失败: {rpc_url}")
                    
            except Exception as e:
                logger.warning(f"RPC节点 {i+1} 连接异常: {e}")
                continue
        
        logger.error("所有RPC节点连接失败")
        return False
    
    def _switch_rpc_node(self) -> bool:
        """切换到下一个RPC节点"""
        original_index = self.current_rpc_index
        
        for i in range(len(self.config.RPC_NODES)):
            self.current_rpc_index = (self.current_rpc_index + 1) % len(self.config.RPC_NODES)
            
            if self._connect_to_rpc():
                logger.info(f"已切换到RPC节点 {self.current_rpc_index + 1}")
                return True
        
        logger.error("所有RPC节点都无法连接")
        self.current_rpc_index = original_index
        return False
    
    def _initialize_token_contract(self) -> bool:
        """初始化代币合约"""
        try:
            if not self.config.TOKEN_CONTRACT_ADDRESS:
                logger.error("未配置代币合约地址")
                return False
            
            # ERC20代币合约ABI（简化版，只包含必要的方法）
            erc20_abi = [
                {
                    "constant": True,
                    "inputs": [{"name": "_owner", "type": "address"}],
                    "name": "balanceOf",
                    "outputs": [{"name": "balance", "type": "uint256"}],
                    "type": "function"
                },
                {
                    "constant": False,
                    "inputs": [
                        {"name": "_to", "type": "address"},
                        {"name": "_value", "type": "uint256"}
                    ],
                    "name": "transfer",
                    "outputs": [{"name": "", "type": "bool"}],
                    "type": "function"
                },
                {
                    "constant": True,
                    "inputs": [],
                    "name": "decimals",
                    "outputs": [{"name": "", "type": "uint8"}],
                    "type": "function"
                }
            ]
            
            self.token_contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(self.config.TOKEN_CONTRACT_ADDRESS),
                abi=erc20_abi
            )
            
            logger.info(f"代币合约初始化成功: {self.config.TOKEN_CONTRACT_ADDRESS}")
            return True
            
        except Exception as e:
            logger.error(f"代币合约初始化失败: {e}")
            return False
    
    def check_balances(self) -> Dict[str, float]:
        """检查发送账号的BNB和代币余额"""
        try:
            # 检查BNB余额
            bnb_balance_wei = self.w3.eth.get_balance(self.account.address)
            bnb_balance = self.w3.from_wei(bnb_balance_wei, 'ether')
            
            # 检查代币余额
            token_balance_wei = self.token_contract.functions.balanceOf(self.account.address).call()
            token_balance = token_balance_wei / (10 ** self.config.TOKEN_DECIMALS)
            
            balances = {
                'bnb': float(bnb_balance),
                'token': float(token_balance)
            }
            
            logger.info(f"账号余额 - BNB: {balances['bnb']:.6f}, 代币: {balances['token']:.2f}")
            return balances
            
        except Exception as e:
            logger.error(f"检查余额失败: {e}")
            return {'bnb': 0, 'token': 0}
    
    def is_balance_sufficient(self, required_token_amount: float) -> bool:
        """检查余额是否足够"""
        try:
            balances = self.check_balances()
            
            # 检查BNB余额（用于支付gas费）
            if balances['bnb'] < self.config.MIN_BNB_BALANCE:
                logger.warning(f"BNB余额不足: {balances['bnb']:.6f} < {self.config.MIN_BNB_BALANCE}")
                return False
            
            # 检查代币余额
            if balances['token'] < required_token_amount:
                logger.warning(f"代币余额不足: {balances['token']:.2f} < {required_token_amount:.2f}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"余额检查失败: {e}")
            return False
    
    def send_token(self, to_address: str, amount: float) -> Optional[str]:
        """发送代币"""
        try:
            # 验证地址格式
            to_address = Web3.to_checksum_address(to_address)
            
            # 转换金额为wei
            amount_wei = int(amount * (10 ** self.config.TOKEN_DECIMALS))
            
            # 构建交易
            transaction = self.token_contract.functions.transfer(to_address, amount_wei).build_transaction({
                'from': self.account.address,
                'gas': self.config.GAS_LIMIT,
                'gasPrice': self.w3.to_wei(self.config.GAS_PRICE_GWEI, 'gwei'),
                'nonce': self.w3.eth.get_transaction_count(self.account.address),
            })
            
            # 签名交易
            signed_txn = self.w3.eth.account.sign_transaction(transaction, self.config.SENDER_PRIVATE_KEY)
            
            # 发送交易
            tx_hash = self.w3.eth.send_raw_transaction(signed_txn.rawTransaction)
            tx_hash_hex = tx_hash.hex()
            
            logger.info(f"代币发送成功 - 接收地址: {to_address}, 金额: {amount}, 交易哈希: {tx_hash_hex}")
            return tx_hash_hex
            
        except Exception as e:
            logger.error(f"代币发送失败 - 接收地址: {to_address}, 金额: {amount}, 错误: {e}")
            
            # 如果是网络问题，尝试切换RPC节点
            if "connection" in str(e).lower() or "timeout" in str(e).lower():
                logger.info("检测到网络问题，尝试切换RPC节点")
                if self._switch_rpc_node():
                    # 重试一次
                    return self.send_token(to_address, amount)
            
            return None
    
    def get_transaction_receipt(self, tx_hash: str) -> Optional[Dict[str, Any]]:
        """获取交易回执"""
        try:
            receipt = self.w3.eth.get_transaction_receipt(tx_hash)
            return dict(receipt)
            
        except TransactionNotFound:
            logger.warning(f"交易未找到: {tx_hash}")
            return None
        except Exception as e:
            logger.error(f"获取交易回执失败: {tx_hash}, 错误: {e}")
            return None
    
    def is_transaction_confirmed(self, tx_hash: str) -> bool:
        """检查交易是否已确认"""
        try:
            receipt = self.get_transaction_receipt(tx_hash)
            if receipt is None:
                return False
            
            # 检查交易状态
            if receipt.get('status') == 1:
                logger.info(f"交易已确认: {tx_hash}")
                return True
            else:
                logger.warning(f"交易失败: {tx_hash}")
                return False
                
        except Exception as e:
            logger.error(f"检查交易确认状态失败: {tx_hash}, 错误: {e}")
            return False
    
    def wait_for_transaction_confirmation(self, tx_hash: str, timeout: int = 300) -> bool:
        """等待交易确认"""
        try:
            logger.info(f"等待交易确认: {tx_hash}")
            
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=timeout)
            
            if receipt.status == 1:
                logger.info(f"交易确认成功: {tx_hash}")
                return True
            else:
                logger.warning(f"交易失败: {tx_hash}")
                return False
                
        except TimeExhausted:
            logger.warning(f"交易确认超时: {tx_hash}")
            return False
        except Exception as e:
            logger.error(f"等待交易确认失败: {tx_hash}, 错误: {e}")
            return False
    
    def get_gas_price(self) -> int:
        """获取当前gas价格"""
        try:
            gas_price = self.w3.eth.gas_price
            return gas_price
        except Exception as e:
            logger.error(f"获取gas价格失败: {e}")
            return self.w3.to_wei(self.config.GAS_PRICE_GWEI, 'gwei')
    
    def estimate_gas(self, to_address: str, amount: float) -> int:
        """估算gas消耗"""
        try:
            to_address = Web3.to_checksum_address(to_address)
            amount_wei = int(amount * (10 ** self.config.TOKEN_DECIMALS))
            
            gas_estimate = self.token_contract.functions.transfer(to_address, amount_wei).estimate_gas({
                'from': self.account.address
            })
            
            # 增加20%的缓冲
            return int(gas_estimate * 1.2)
            
        except Exception as e:
            logger.error(f"估算gas失败: {e}")
            return self.config.GAS_LIMIT
