#!/usr/bin/env python3
"""
BNB链代币空投服务主程序
"""
import os
import sys
import signal
import logging
import argparse
from datetime import datetime
from airdrop_service import AirdropService
from config import Config

def setup_logging():
    """设置日志配置"""
    config = Config()
    
    # 创建日志目录
    log_dir = os.path.dirname(config.LOG_FILE)
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)
    
    # 配置日志格式
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # 配置日志处理器
    handlers = []
    
    # 文件处理器
    file_handler = logging.FileHandler(config.LOG_FILE, encoding='utf-8')
    file_handler.setLevel(getattr(logging, config.LOG_LEVEL))
    file_handler.setFormatter(logging.Formatter(log_format))
    handlers.append(file_handler)
    
    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter(log_format))
    handlers.append(console_handler)
    
    # 配置根日志器
    logging.basicConfig(
        level=getattr(logging, config.LOG_LEVEL),
        format=log_format,
        handlers=handlers
    )
    
    # 设置第三方库日志级别
    logging.getLogger('web3').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('pymysql').setLevel(logging.WARNING)

def signal_handler(signum, frame):
    """信号处理器"""
    logger = logging.getLogger(__name__)
    logger.info(f"收到信号 {signum}，正在停止服务...")
    if hasattr(signal_handler, 'service'):
        signal_handler.service.stop()
    sys.exit(0)

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='BNB链代币空投服务')
    parser.add_argument('--daemon', action='store_true', help='以守护进程模式运行')
    parser.add_argument('--status', action='store_true', help='显示服务状态')
    parser.add_argument('--test', action='store_true', help='测试模式，只运行一次扫描')
    
    args = parser.parse_args()
    
    # 设置日志
    setup_logging()
    logger = logging.getLogger(__name__)
    
    logger.info("=" * 60)
    logger.info("BNB链代币空投服务启动")
    logger.info(f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)
    
    try:
        # 创建服务实例
        service = AirdropService()
        signal_handler.service = service  # 用于信号处理
        
        # 注册信号处理器
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        if args.status:
            # 显示状态模式
            if service.initialize():
                status = service.get_service_status()
                print("\n服务状态:")
                print(f"  运行状态: {'运行中' if status['is_running'] else '已停止'}")
                print(f"  扫描间隔: {status.get('current_scan_interval', 'N/A')} 秒")
                print(f"  区块链连接: {'已连接' if status.get('blockchain_connected') else '未连接'}")
                print(f"  数据库连接: {'已连接' if status.get('database_connected') else '未连接'}")
                
                if 'statistics' in status:
                    stats = status['statistics']
                    print("\n统计信息:")
                    for stat in stats.get('status_stats', []):
                        status_name = {0: '待发送', 1: '已发送', 2: '发送成功'}.get(stat['aflag'], '未知')
                        print(f"  {status_name}: {stat['count']} 条")
            else:
                print("服务初始化失败")
                sys.exit(1)
        
        elif args.test:
            # 测试模式
            logger.info("运行测试模式...")
            if service.initialize():
                service._scan_and_process()
                logger.info("测试模式完成")
            else:
                logger.error("服务初始化失败")
                sys.exit(1)
        
        else:
            # 正常模式
            if args.daemon:
                logger.info("以守护进程模式运行")
                # 这里可以添加守护进程逻辑
                # 例如：fork进程、重定向标准输入输出等
            
            # 启动服务
            service.start()
    
    except KeyboardInterrupt:
        logger.info("收到键盘中断信号")
    except Exception as e:
        logger.error(f"服务运行异常: {e}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("服务已退出")

if __name__ == '__main__':
    main()
