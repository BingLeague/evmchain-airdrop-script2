"""
空投服务主模块 - 实现空投扫描、发送、确认等核心逻辑
"""
import time
import logging
import threading
from typing import List, Dict, Optional
from database import DatabaseManager
from blockchain import BlockchainManager
from config import Config

logger = logging.getLogger(__name__)

class AirdropService:
    def __init__(self):
        self.config = Config()
        self.db_manager = DatabaseManager()
        self.blockchain_manager = BlockchainManager()
        self.is_running = False
        self.current_scan_interval = self.config.DEFAULT_SCAN_INTERVAL
        self.lock = threading.Lock()
        
    def initialize(self) -> bool:
        """初始化服务"""
        try:
            # 初始化数据库连接
            if not self.db_manager.connect():
                logger.error("数据库连接失败")
                return False
            
            # 创建数据库表
            if not self.db_manager.create_tables():
                logger.error("数据库表创建失败")
                return False
            
            # 初始化区块链连接
            if not self.blockchain_manager.initialize():
                logger.error("区块链连接失败")
                return False
            
            logger.info("空投服务初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"服务初始化失败: {e}")
            return False
    
    def start(self):
        """启动空投服务"""
        if not self.initialize():
            logger.error("服务初始化失败，无法启动")
            return
        
        self.is_running = True
        logger.info("空投服务已启动")
        
        # 启动确认线程
        confirmation_thread = threading.Thread(target=self._confirmation_worker, daemon=True)
        confirmation_thread.start()
        
        # 主循环
        while self.is_running:
            try:
                self._scan_and_process()
                self._adjust_scan_interval()
                
                logger.info(f"等待 {self.current_scan_interval} 秒后进行下次扫描")
                time.sleep(self.current_scan_interval)
                
            except KeyboardInterrupt:
                logger.info("收到停止信号")
                break
            except Exception as e:
                logger.error(f"主循环异常: {e}")
                time.sleep(10)  # 异常时等待10秒再继续
        
        self.stop()
    
    def stop(self):
        """停止空投服务"""
        self.is_running = False
        self.db_manager.disconnect()
        logger.info("空投服务已停止")
    
    def _scan_and_process(self):
        """扫描并处理空投记录"""
        try:
            # 获取待发送的空投记录
            pending_airdrops = self.db_manager.get_pending_airdrops(self.config.BATCH_SIZE)
            
            if not pending_airdrops:
                logger.info("没有待发送的空投记录")
                return
            
            logger.info(f"开始处理 {len(pending_airdrops)} 条空投记录")
            
            # 检查发送账号余额
            if not self._check_sender_balance(pending_airdrops):
                return
            
            # 处理每条空投记录
            processed_count = 0
            for airdrop in pending_airdrops:
                if not self.is_running:
                    break
                
                if self._process_single_airdrop(airdrop):
                    processed_count += 1
                
                # 避免过于频繁的请求
                time.sleep(1)
            
            logger.info(f"本次处理完成，成功处理 {processed_count} 条记录")
            
        except Exception as e:
            logger.error(f"扫描处理异常: {e}")
    
    def _check_sender_balance(self, airdrops: List[Dict]) -> bool:
        """检查发送账号余额是否足够"""
        try:
            # 计算总需要的代币数量
            total_required = sum(float(airdrop['amount']) for airdrop in airdrops)
            
            # 检查余额
            if not self.blockchain_manager.is_balance_sufficient(total_required):
                logger.error(f"发送账号余额不足，需要 {total_required:.2f} 代币")
                
                # 记录错误
                for airdrop in airdrops:
                    self.db_manager.log_error(
                        airdrop['id'],
                        'INSUFFICIENT_BALANCE',
                        f'发送账号余额不足，需要 {total_required:.2f} 代币'
                    )
                
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"余额检查失败: {e}")
            return False
    
    def _process_single_airdrop(self, airdrop: Dict) -> bool:
        """处理单条空投记录"""
        airdrop_id = airdrop['id']
        address = airdrop['address']
        amount = float(airdrop['amount'])
        retry_count = airdrop['retry']
        
        try:
            # 检查重试次数
            if retry_count >= self.config.MAX_RETRY_COUNT:
                logger.warning(f"空投记录 {airdrop_id} 重试次数已达上限，跳过处理")
                self.db_manager.log_error(
                    airdrop_id,
                    'MAX_RETRY_EXCEEDED',
                    f'重试次数已达上限: {retry_count}'
                )
                return False
            
            # 发送代币
            tx_hash = self.blockchain_manager.send_token(address, amount)
            
            if tx_hash:
                # 立即更新数据库状态，防止重复发送
                if self.db_manager.update_airdrop_status(airdrop_id, 1, tx_hash):
                    logger.info(f"空投记录 {airdrop_id} 状态已更新为已发送")
                    return True
                else:
                    logger.error(f"空投记录 {airdrop_id} 状态更新失败，可能存在并发问题")
                    # 状态更新失败，立即停止程序
                    self.is_running = False
                    return False
            else:
                # 发送失败，增加重试次数
                self.db_manager.increment_retry_count(airdrop_id)
                self.db_manager.log_error(
                    airdrop_id,
                    'SEND_FAILED',
                    f'代币发送失败，地址: {address}, 金额: {amount}'
                )
                return False
                
        except Exception as e:
            logger.error(f"处理空投记录 {airdrop_id} 异常: {e}")
            self.db_manager.increment_retry_count(airdrop_id)
            self.db_manager.log_error(
                airdrop_id,
                'PROCESS_ERROR',
                f'处理异常: {str(e)}'
            )
            return False
    
    def _confirmation_worker(self):
        """交易确认工作线程"""
        logger.info("交易确认线程已启动")
        
        while self.is_running:
            try:
                # 获取已发送但未确认的交易
                pending_transactions = self.db_manager.get_pending_transactions()
                
                for tx in pending_transactions:
                    if not self.is_running:
                        break
                    
                    self._check_transaction_confirmation(tx)
                
                # 每30秒检查一次
                time.sleep(30)
                
            except Exception as e:
                logger.error(f"交易确认线程异常: {e}")
                time.sleep(10)
    
    def _check_transaction_confirmation(self, tx: Dict):
        """检查交易确认状态"""
        tx_hash = tx['tx_hash']
        airdrop_id = tx['id']
        
        try:
            if self.blockchain_manager.is_transaction_confirmed(tx_hash):
                # 交易已确认，更新状态
                if self.db_manager.update_airdrop_status(airdrop_id, 2):
                    logger.info(f"空投记录 {airdrop_id} 交易已确认: {tx_hash}")
                else:
                    logger.error(f"空投记录 {airdrop_id} 状态更新失败")
            else:
                # 检查交易是否超时（超过1小时未确认）
                # 这里可以添加超时逻辑
                pass
                
        except Exception as e:
            logger.error(f"检查交易确认失败: {tx_hash}, 错误: {e}")
    
    def _adjust_scan_interval(self):
        """动态调整扫描间隔"""
        try:
            # 获取待发送记录数量
            pending_airdrops = self.db_manager.get_pending_airdrops()
            pending_count = len(pending_airdrops)
            
            # 根据待处理数量调整间隔
            if pending_count == 0:
                # 没有待处理记录，延长间隔
                new_interval = min(self.current_scan_interval * 1.5, self.config.MAX_SCAN_INTERVAL)
            elif pending_count > self.config.BATCH_SIZE * 2:
                # 待处理记录较多，缩短间隔
                new_interval = max(self.current_scan_interval * 0.7, self.config.MIN_SCAN_INTERVAL)
            else:
                # 正常情况，保持当前间隔
                new_interval = self.current_scan_interval
            
            if abs(new_interval - self.current_scan_interval) > 5:  # 只有变化超过5秒才调整
                old_interval = self.current_scan_interval
                self.current_scan_interval = int(new_interval)
                logger.info(f"扫描间隔已调整: {old_interval}s -> {self.current_scan_interval}s (待处理: {pending_count})")
                
        except Exception as e:
            logger.error(f"调整扫描间隔失败: {e}")
    
    def get_service_status(self) -> Dict:
        """获取服务状态"""
        try:
            stats = self.db_manager.get_error_statistics()
            
            return {
                'is_running': self.is_running,
                'current_scan_interval': self.current_scan_interval,
                'blockchain_connected': self.blockchain_manager.w3 is not None,
                'database_connected': self.db_manager.connection is not None,
                'statistics': stats
            }
            
        except Exception as e:
            logger.error(f"获取服务状态失败: {e}")
            return {'is_running': self.is_running, 'error': str(e)}
