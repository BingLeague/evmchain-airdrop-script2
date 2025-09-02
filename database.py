"""
数据库连接和操作模块
"""
import pymysql
import logging
from typing import List, Dict, Optional, Tuple
from config import Config

logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self):
        self.config = Config()
        self.connection = None
        
    def connect(self):
        """建立数据库连接"""
        try:
            self.connection = pymysql.connect(
                host=self.config.DB_HOST,
                port=self.config.DB_PORT,
                user=self.config.DB_USER,
                password=self.config.DB_PASSWORD,
                database=self.config.DB_NAME,
                charset='utf8mb4',
                autocommit=False
            )
            logger.info("数据库连接成功")
            return True
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            return False
    
    def disconnect(self):
        """关闭数据库连接"""
        if self.connection:
            self.connection.close()
            logger.info("数据库连接已关闭")
    
    def create_tables(self):
        """创建必要的表结构"""
        try:
            cursor = self.connection.cursor()
            
            # 创建airdrop表
            airdrop_table_sql = """
            CREATE TABLE IF NOT EXISTS airdrop (
                id INT AUTO_INCREMENT PRIMARY KEY,
                userid VARCHAR(100) NOT NULL,
                address VARCHAR(42) NOT NULL,
                amount DECIMAL(36,18) NOT NULL,
                aflag TINYINT DEFAULT 0 COMMENT '发送标志: 0-待发送, 1-已发送, 2-发送成功',
                stime TIMESTAMP NULL COMMENT '发送时间',
                retry INT DEFAULT 0 COMMENT '重试次数',
                tx_hash VARCHAR(66) NULL COMMENT '交易哈希',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_aflag (aflag),
                INDEX idx_address (address),
                INDEX idx_userid (userid)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
            
            # 创建错误日志表
            error_table_sql = """
            CREATE TABLE IF NOT EXISTS airdrop_errors (
                id INT AUTO_INCREMENT PRIMARY KEY,
                airdrop_id INT,
                error_type VARCHAR(50) NOT NULL,
                error_message TEXT NOT NULL,
                retry_count INT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (airdrop_id) REFERENCES airdrop(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """
            
            cursor.execute(airdrop_table_sql)
            cursor.execute(error_table_sql)
            self.connection.commit()
            
            logger.info("数据库表创建成功")
            return True
            
        except Exception as e:
            logger.error(f"创建数据库表失败: {e}")
            self.connection.rollback()
            return False
        finally:
            if cursor:
                cursor.close()
    
    def get_pending_airdrops(self, limit: int = None) -> List[Dict]:
        """获取待发送的空投记录"""
        try:
            cursor = self.connection.cursor(pymysql.cursors.DictCursor)
            
            limit_clause = f"LIMIT {limit}" if limit else ""
            
            sql = f"""
            SELECT id, userid, address, amount, retry 
            FROM airdrop 
            WHERE aflag = 0 
            ORDER BY id ASC 
            {limit_clause}
            """
            
            cursor.execute(sql)
            results = cursor.fetchall()
            
            logger.info(f"获取到 {len(results)} 条待发送的空投记录")
            return results
            
        except Exception as e:
            logger.error(f"获取待发送空投记录失败: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
    
    def update_airdrop_status(self, airdrop_id: int, status: int, tx_hash: str = None) -> bool:
        """更新空投状态"""
        try:
            cursor = self.connection.cursor()
            
            if status == 1:  # 已发送
                sql = """
                UPDATE airdrop 
                SET aflag = %s, stime = NOW(), tx_hash = %s 
                WHERE id = %s AND aflag = 0
                """
                cursor.execute(sql, (status, tx_hash, airdrop_id))
            else:  # 其他状态
                sql = "UPDATE airdrop SET aflag = %s WHERE id = %s"
                cursor.execute(sql, (status, airdrop_id))
            
            affected_rows = cursor.rowcount
            self.connection.commit()
            
            if affected_rows > 0:
                logger.info(f"成功更新空投记录 {airdrop_id} 状态为 {status}")
                return True
            else:
                logger.warning(f"更新空投记录 {airdrop_id} 状态失败，可能已被其他进程处理")
                return False
                
        except Exception as e:
            logger.error(f"更新空投状态失败: {e}")
            self.connection.rollback()
            return False
        finally:
            if cursor:
                cursor.close()
    
    def increment_retry_count(self, airdrop_id: int) -> bool:
        """增加重试次数"""
        try:
            cursor = self.connection.cursor()
            sql = "UPDATE airdrop SET retry = retry + 1 WHERE id = %s"
            cursor.execute(sql, (airdrop_id,))
            self.connection.commit()
            
            logger.info(f"增加空投记录 {airdrop_id} 的重试次数")
            return True
            
        except Exception as e:
            logger.error(f"增加重试次数失败: {e}")
            self.connection.rollback()
            return False
        finally:
            if cursor:
                cursor.close()
    
    def log_error(self, airdrop_id: int, error_type: str, error_message: str) -> bool:
        """记录错误信息"""
        try:
            cursor = self.connection.cursor()
            sql = """
            INSERT INTO airdrop_errors (airdrop_id, error_type, error_message, retry_count)
            VALUES (%s, %s, %s, (SELECT retry FROM airdrop WHERE id = %s))
            """
            cursor.execute(sql, (airdrop_id, error_type, error_message, airdrop_id))
            self.connection.commit()
            
            logger.info(f"记录错误信息: 空投ID {airdrop_id}, 错误类型 {error_type}")
            return True
            
        except Exception as e:
            logger.error(f"记录错误信息失败: {e}")
            self.connection.rollback()
            return False
        finally:
            if cursor:
                cursor.close()
    
    def get_pending_transactions(self) -> List[Dict]:
        """获取已发送但未确认的交易"""
        try:
            cursor = self.connection.cursor(pymysql.cursors.DictCursor)
            sql = """
            SELECT id, tx_hash, address, amount 
            FROM airdrop 
            WHERE aflag = 1 AND tx_hash IS NOT NULL
            ORDER BY stime ASC
            """
            
            cursor.execute(sql)
            results = cursor.fetchall()
            
            logger.info(f"获取到 {len(results)} 条待确认的交易")
            return results
            
        except Exception as e:
            logger.error(f"获取待确认交易失败: {e}")
            return []
        finally:
            if cursor:
                cursor.close()
    
    def get_error_statistics(self) -> Dict:
        """获取错误统计信息"""
        try:
            cursor = self.connection.cursor(pymysql.cursors.DictCursor)
            
            # 获取各种状态的统计
            sql = """
            SELECT 
                aflag,
                COUNT(*) as count,
                SUM(amount) as total_amount
            FROM airdrop 
            GROUP BY aflag
            """
            cursor.execute(sql)
            status_stats = cursor.fetchall()
            
            # 获取错误统计
            error_sql = """
            SELECT 
                error_type,
                COUNT(*) as count
            FROM airdrop_errors 
            WHERE created_at >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
            GROUP BY error_type
            """
            cursor.execute(error_sql)
            error_stats = cursor.fetchall()
            
            return {
                'status_stats': status_stats,
                'error_stats': error_stats
            }
            
        except Exception as e:
            logger.error(f"获取统计信息失败: {e}")
            return {'status_stats': [], 'error_stats': []}
        finally:
            if cursor:
                cursor.close()
