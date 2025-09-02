#!/usr/bin/env python3
"""
系统测试脚本 - 用于验证空投服务的各个组件
"""
import sys
import logging
from config import Config
from database import DatabaseManager
from blockchain import BlockchainManager
from error_handler import HealthChecker

def setup_logging():
    """设置测试日志"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

def test_config():
    """测试配置加载"""
    print("=" * 50)
    print("测试配置加载...")
    
    try:
        config = Config()
        print(f"✓ 数据库主机: {config.DB_HOST}")
        print(f"✓ 数据库端口: {config.DB_PORT}")
        print(f"✓ 数据库名称: {config.DB_NAME}")
        print(f"✓ RPC节点数量: {len(config.RPC_NODES)}")
        print(f"✓ 代币合约地址: {config.TOKEN_CONTRACT_ADDRESS}")
        print(f"✓ 扫描间隔: {config.DEFAULT_SCAN_INTERVAL}秒")
        return True
    except Exception as e:
        print(f"✗ 配置加载失败: {e}")
        return False

def test_database():
    """测试数据库连接"""
    print("=" * 50)
    print("测试数据库连接...")
    
    try:
        db_manager = DatabaseManager()
        
        if not db_manager.connect():
            print("✗ 数据库连接失败")
            return False
        
        print("✓ 数据库连接成功")
        
        # 测试表创建
        if db_manager.create_tables():
            print("✓ 数据库表创建成功")
        else:
            print("✗ 数据库表创建失败")
            return False
        
        # 测试查询
        pending_airdrops = db_manager.get_pending_airdrops(5)
        print(f"✓ 查询待发送记录: {len(pending_airdrops)} 条")
        
        db_manager.disconnect()
        return True
        
    except Exception as e:
        print(f"✗ 数据库测试失败: {e}")
        return False

def test_blockchain():
    """测试区块链连接"""
    print("=" * 50)
    print("测试区块链连接...")
    
    try:
        blockchain_manager = BlockchainManager()
        
        if not blockchain_manager.initialize():
            print("✗ 区块链初始化失败")
            return False
        
        print("✓ 区块链连接成功")
        
        # 测试余额检查
        balances = blockchain_manager.check_balances()
        print(f"✓ BNB余额: {balances['bnb']:.6f}")
        print(f"✓ 代币余额: {balances['token']:.2f}")
        
        # 测试RPC节点
        print(f"✓ 当前RPC节点: {blockchain_manager.current_rpc_index + 1}")
        
        return True
        
    except Exception as e:
        print(f"✗ 区块链测试失败: {e}")
        return False

def test_health_checker():
    """测试健康检查器"""
    print("=" * 50)
    print("测试健康检查器...")
    
    try:
        health_checker = HealthChecker()
        
        # 检查数据库健康状态
        db_health = health_checker.check_database_health()
        if db_health['status'] == 'healthy':
            print("✓ 数据库健康检查通过")
        else:
            print(f"✗ 数据库健康检查失败: {db_health['message']}")
            return False
        
        # 检查区块链健康状态
        bc_health = health_checker.check_blockchain_health()
        if bc_health['status'] == 'healthy':
            print("✓ 区块链健康检查通过")
            print(f"  - BNB余额: {bc_health['bnb_balance']:.6f}")
            print(f"  - 代币余额: {bc_health['token_balance']:.2f}")
            print(f"  - RPC节点: {bc_health['rpc_node']}")
        else:
            print(f"✗ 区块链健康检查失败: {bc_health['message']}")
            return False
        
        return True
        
    except Exception as e:
        print(f"✗ 健康检查测试失败: {e}")
        return False

def test_sample_data():
    """测试示例数据插入"""
    print("=" * 50)
    print("测试示例数据插入...")
    
    try:
        db_manager = DatabaseManager()
        
        if not db_manager.connect():
            print("✗ 数据库连接失败")
            return False
        
        # 插入测试数据
        cursor = db_manager.connection.cursor()
        
        # 检查是否已有测试数据
        cursor.execute("SELECT COUNT(*) FROM airdrop WHERE userid = 'test_user'")
        existing_count = cursor.fetchone()[0]
        
        if existing_count == 0:
            # 插入测试数据
            test_data = [
                ('test_user_1', '0x742d35Cc6634C0532925a3b8D4C9db96C4b4d8b6', 100.0),
                ('test_user_2', '0x8ba1f109551bD432803012645Hac136c', 200.0),
                ('test_user_3', '0x1234567890123456789012345678901234567890', 300.0),
            ]
            
            for userid, address, amount in test_data:
                cursor.execute("""
                    INSERT INTO airdrop (userid, address, amount, aflag, retry)
                    VALUES (%s, %s, %s, 0, 0)
                """, (userid, address, amount))
            
            db_manager.connection.commit()
            print(f"✓ 插入了 {len(test_data)} 条测试数据")
        else:
            print(f"✓ 已存在 {existing_count} 条测试数据")
        
        # 查询测试数据
        cursor.execute("SELECT COUNT(*) FROM airdrop WHERE aflag = 0")
        pending_count = cursor.fetchone()[0]
        print(f"✓ 待发送记录总数: {pending_count}")
        
        cursor.close()
        db_manager.disconnect()
        return True
        
    except Exception as e:
        print(f"✗ 示例数据测试失败: {e}")
        return False

def main():
    """主测试函数"""
    setup_logging()
    
    print("BNB链代币空投服务 - 系统测试")
    print("=" * 60)
    
    tests = [
        ("配置加载", test_config),
        ("数据库连接", test_database),
        ("区块链连接", test_blockchain),
        ("健康检查器", test_health_checker),
        ("示例数据", test_sample_data),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
                print(f"✓ {test_name} 测试通过")
            else:
                print(f"✗ {test_name} 测试失败")
        except Exception as e:
            print(f"✗ {test_name} 测试异常: {e}")
        
        print()
    
    print("=" * 60)
    print(f"测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("🎉 所有测试通过！系统准备就绪。")
        return 0
    else:
        print("⚠️  部分测试失败，请检查配置和依赖。")
        return 1

if __name__ == '__main__':
    sys.exit(main())
