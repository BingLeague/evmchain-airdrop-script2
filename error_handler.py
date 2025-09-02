"""
错误处理和监控模块
"""
import os
import logging
import smtplib
import json
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List, Optional
from database import DatabaseManager
from config import Config

logger = logging.getLogger(__name__)

class ErrorHandler:
    def __init__(self):
        self.config = Config()
        self.db_manager = DatabaseManager()
        
    def handle_critical_error(self, error_type: str, error_message: str, airdrop_id: int = None):
        """处理严重错误"""
        try:
            logger.critical(f"严重错误 - 类型: {error_type}, 消息: {error_message}")
            
            # 记录到数据库
            if airdrop_id:
                self.db_manager.log_error(airdrop_id, error_type, error_message)
            
            # 发送告警通知
            self._send_alert(error_type, error_message, airdrop_id)
            
        except Exception as e:
            logger.error(f"处理严重错误失败: {e}")
    
    def handle_retry_error(self, airdrop_id: int, error_type: str, error_message: str, retry_count: int):
        """处理重试错误"""
        try:
            logger.warning(f"重试错误 - 空投ID: {airdrop_id}, 类型: {error_type}, 重试次数: {retry_count}")
            
            # 记录错误
            self.db_manager.log_error(airdrop_id, error_type, error_message)
            
            # 如果达到最大重试次数，发送告警
            if retry_count >= self.config.MAX_RETRY_COUNT:
                self._send_alert(
                    f"MAX_RETRY_EXCEEDED_{error_type}",
                    f"空投ID {airdrop_id} 重试次数已达上限: {retry_count}",
                    airdrop_id
                )
            
        except Exception as e:
            logger.error(f"处理重试错误失败: {e}")
    
    def _send_alert(self, error_type: str, error_message: str, airdrop_id: int = None):
        """发送告警通知"""
        try:
            # 这里可以实现邮件、短信、钉钉等通知方式
            # 示例：发送邮件通知
            self._send_email_alert(error_type, error_message, airdrop_id)
            
        except Exception as e:
            logger.error(f"发送告警失败: {e}")
    
    def _send_email_alert(self, error_type: str, error_message: str, airdrop_id: int = None):
        """发送邮件告警"""
        try:
            # 邮件配置（需要从环境变量或配置文件读取）
            smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
            smtp_port = int(os.getenv('SMTP_PORT', 587))
            smtp_user = os.getenv('SMTP_USER')
            smtp_password = os.getenv('SMTP_PASSWORD')
            alert_email = os.getenv('ALERT_EMAIL')
            
            if not all([smtp_user, smtp_password, alert_email]):
                logger.warning("邮件配置不完整，跳过邮件告警")
                return
            
            # 创建邮件内容
            msg = MIMEMultipart()
            msg['From'] = smtp_user
            msg['To'] = alert_email
            msg['Subject'] = f"空投服务告警 - {error_type}"
            
            body = f"""
空投服务发生严重错误：

错误类型: {error_type}
错误消息: {error_message}
空投ID: {airdrop_id if airdrop_id else 'N/A'}
发生时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

请及时处理！
            """
            
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            # 发送邮件
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
            server.quit()
            
            logger.info(f"告警邮件已发送: {error_type}")
            
        except Exception as e:
            logger.error(f"发送邮件告警失败: {e}")
    
    def get_error_summary(self, hours: int = 24) -> Dict:
        """获取错误摘要"""
        try:
            if not self.db_manager.connect():
                return {'error': '数据库连接失败'}
            
            cursor = self.db_manager.connection.cursor()
            
            # 获取指定时间内的错误统计
            sql = """
            SELECT 
                error_type,
                COUNT(*) as count,
                MAX(created_at) as last_error_time
            FROM airdrop_errors 
            WHERE created_at >= %s
            GROUP BY error_type
            ORDER BY count DESC
            """
            
            since_time = datetime.now() - timedelta(hours=hours)
            cursor.execute(sql, (since_time,))
            results = cursor.fetchall()
            
            # 获取总错误数
            total_sql = """
            SELECT COUNT(*) as total_count
            FROM airdrop_errors 
            WHERE created_at >= %s
            """
            cursor.execute(total_sql, (since_time,))
            total_count = cursor.fetchone()[0]
            
            return {
                'total_errors': total_count,
                'error_types': results,
                'time_range_hours': hours
            }
            
        except Exception as e:
            logger.error(f"获取错误摘要失败: {e}")
            return {'error': str(e)}
        finally:
            if cursor:
                cursor.close()
            self.db_manager.disconnect()
    
    def cleanup_old_errors(self, days: int = 30):
        """清理旧的错误记录"""
        try:
            if not self.db_manager.connect():
                return False
            
            cursor = self.db_manager.connection.cursor()
            
            # 删除指定天数前的错误记录
            sql = "DELETE FROM airdrop_errors WHERE created_at < %s"
            cutoff_time = datetime.now() - timedelta(days=days)
            cursor.execute(sql, (cutoff_time,))
            
            deleted_count = cursor.rowcount
            self.db_manager.connection.commit()
            
            logger.info(f"清理了 {deleted_count} 条旧错误记录")
            return True
            
        except Exception as e:
            logger.error(f"清理旧错误记录失败: {e}")
            return False
        finally:
            if cursor:
                cursor.close()
            self.db_manager.disconnect()

class HealthChecker:
    """健康检查器"""
    
    def __init__(self):
        self.config = Config()
        self.db_manager = DatabaseManager()
    
    def check_database_health(self) -> Dict:
        """检查数据库健康状态"""
        try:
            if not self.db_manager.connect():
                return {'status': 'error', 'message': '数据库连接失败'}
            
            cursor = self.db_manager.connection.cursor()
            
            # 检查连接
            cursor.execute("SELECT 1")
            cursor.fetchone()
            
            # 检查表是否存在
            cursor.execute("SHOW TABLES LIKE 'airdrop'")
            airdrop_table_exists = cursor.fetchone() is not None
            
            cursor.execute("SHOW TABLES LIKE 'airdrop_errors'")
            error_table_exists = cursor.fetchone() is not None
            
            return {
                'status': 'healthy',
                'connection': True,
                'airdrop_table': airdrop_table_exists,
                'error_table': error_table_exists
            }
            
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
        finally:
            if cursor:
                cursor.close()
            self.db_manager.disconnect()
    
    def check_blockchain_health(self) -> Dict:
        """检查区块链健康状态"""
        try:
            from blockchain import BlockchainManager
            
            blockchain_manager = BlockchainManager()
            if not blockchain_manager.initialize():
                return {'status': 'error', 'message': '区块链连接失败'}
            
            # 检查余额
            balances = blockchain_manager.check_balances()
            
            return {
                'status': 'healthy',
                'bnb_balance': balances['bnb'],
                'token_balance': balances['token'],
                'rpc_node': blockchain_manager.current_rpc_index + 1
            }
            
        except Exception as e:
            return {'status': 'error', 'message': str(e)}
    
    def run_health_check(self) -> Dict:
        """运行完整健康检查"""
        return {
            'timestamp': datetime.now().isoformat(),
            'database': self.check_database_health(),
            'blockchain': self.check_blockchain_health()
        }
