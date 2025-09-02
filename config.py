"""
配置文件 - 包含数据库连接、RPC节点、私钥等配置信息
"""
import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

class Config:
    # 数据库配置
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = int(os.getenv('DB_PORT', 3306))
    DB_USER = os.getenv('DB_USER', 'root')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')
    DB_NAME = os.getenv('DB_NAME', 'airdrop_db')
    
    # 发送账号私钥（从环境变量读取，更安全）
    SENDER_PRIVATE_KEY = os.getenv('SENDER_PRIVATE_KEY')
    
    # BNB链配置
    # RPC节点列表（按优先级排序）
    RPC_NODES = [
        os.getenv('RPC_NODE_1', 'https://bsc-dataseed1.binance.org'),
        os.getenv('RPC_NODE_2', 'https://bsc-dataseed2.binance.org'),
        os.getenv('RPC_NODE_3', 'https://bsc-dataseed3.binance.org'),
    ]
    
    # 代币合约地址（BNB链上的代币合约）
    TOKEN_CONTRACT_ADDRESS = os.getenv('TOKEN_CONTRACT_ADDRESS')
    
    # 代币精度（通常是18）
    TOKEN_DECIMALS = int(os.getenv('TOKEN_DECIMALS', 18))
    
    # Gas配置
    GAS_LIMIT = int(os.getenv('GAS_LIMIT', 100000))
    GAS_PRICE_GWEI = int(os.getenv('GAS_PRICE_GWEI', 5))
    
    # 扫描配置
    MIN_SCAN_INTERVAL = int(os.getenv('MIN_SCAN_INTERVAL', 30))  # 最小扫描间隔（秒）
    MAX_SCAN_INTERVAL = int(os.getenv('MAX_SCAN_INTERVAL', 300))  # 最大扫描间隔（秒）
    DEFAULT_SCAN_INTERVAL = int(os.getenv('DEFAULT_SCAN_INTERVAL', 60))  # 默认扫描间隔（秒）
    
    # 重试配置
    MAX_RETRY_COUNT = int(os.getenv('MAX_RETRY_COUNT', 3))
    RETRY_DELAY = int(os.getenv('RETRY_DELAY', 10))  # 重试延迟（秒）
    
    # 余额检查配置
    MIN_BNB_BALANCE = float(os.getenv('MIN_BNB_BALANCE', 0.01))  # 最小BNB余额
    MIN_TOKEN_BALANCE = float(os.getenv('MIN_TOKEN_BALANCE', 1000))  # 最小代币余额
    
    # 批量处理配置
    BATCH_SIZE = int(os.getenv('BATCH_SIZE', 10))  # 每次处理的记录数
    
    # 日志配置
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    LOG_FILE = os.getenv('LOG_FILE', '/var/log/airdrop/airdrop.log')
