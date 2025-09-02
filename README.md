# BNB链代币空投服务

一个用于在BNB智能链上自动发送代币空投的Python服务程序。该服务定期扫描MariaDB数据库中的空投记录，自动发送代币到指定地址，并跟踪交易状态。

## 功能特性

- 🔄 **自动扫描**: 定期扫描数据库中的待发送空投记录
- 💰 **代币发送**: 自动发送BNB链上的ERC20代币
- 📊 **状态跟踪**: 实时跟踪交易状态（待发送/已发送/发送成功）
- 🔁 **重试机制**: 发送失败时自动重试，支持最大重试次数限制
- ⚡ **动态间隔**: 根据待处理数量自动调整扫描间隔
- 🛡️ **防重复**: 发送交易后立即更新数据库状态，防止重复发送
- 🔗 **多RPC支持**: 支持多个RPC节点，自动切换故障节点
- 💳 **余额检查**: 发送前检查账号余额，确保有足够的BNB和代币
- 📝 **错误日志**: 详细的错误记录和告警机制
- 🚀 **系统服务**: 支持systemd服务，开机自启动

## 系统要求

- Ubuntu Server 18.04+ 或 CentOS 7+
- Python 3.8+
- MariaDB 10.3+ 或 MySQL 5.7+
- 至少 1GB RAM
- 稳定的网络连接

## 安装步骤

### 1. 克隆项目

```bash
git clone https://github.com/your-repo/bnb-airdrop-service.git
cd bnb-airdrop-service
```

### 2. 运行安装脚本

```bash
sudo ./install.sh
```

安装脚本会自动：
- 创建 `airdrop` 用户
- 安装Python依赖
- 配置systemd服务
- 设置日志轮转
- 创建管理脚本

### 3. 配置环境变量

编辑配置文件：

```bash
sudo nano /etc/airdrop/.env
```

配置以下参数：

```env
# 数据库配置
DB_HOST=localhost
DB_PORT=3306
DB_USER=your_db_user
DB_PASSWORD=your_db_password
DB_NAME=your_database

# 发送账号私钥（请替换为实际的私钥）
SENDER_PRIVATE_KEY=your_private_key_here

# RPC节点配置（按优先级排序）
RPC_NODE_1=https://bsc-dataseed1.binance.org
RPC_NODE_2=https://bsc-dataseed2.binance.org
RPC_NODE_3=https://bsc-dataseed3.binance.org

# 代币合约地址
TOKEN_CONTRACT_ADDRESS=0xYourTokenContractAddress

# 代币精度
TOKEN_DECIMALS=18

# Gas配置
GAS_LIMIT=100000
GAS_PRICE_GWEI=5

# 扫描配置
MIN_SCAN_INTERVAL=30
MAX_SCAN_INTERVAL=300
DEFAULT_SCAN_INTERVAL=60

# 重试配置
MAX_RETRY_COUNT=3
RETRY_DELAY=10

# 余额检查配置
MIN_BNB_BALANCE=0.01
MIN_TOKEN_BALANCE=1000

# 批量处理配置
BATCH_SIZE=10
```

### 4. 创建数据库表

服务会自动创建必要的数据库表，但你需要确保：

1. 数据库已创建
2. 用户有足够的权限
3. 网络连接正常

### 5. 启动服务

```bash
sudo airdrop-start
```

## 数据库表结构

### airdrop表

| 字段名 | 类型 | 说明 |
|--------|------|------|
| id | INT | 主键，自增 |
| userid | VARCHAR(100) | 用户ID |
| address | VARCHAR(42) | 接收地址（EVM地址） |
| amount | DECIMAL(36,18) | 空投数量 |
| aflag | TINYINT | 发送标志：0-待发送，1-已发送，2-发送成功 |
| stime | TIMESTAMP | 发送时间 |
| retry | INT | 重试次数 |
| tx_hash | VARCHAR(66) | 交易哈希 |
| created_at | TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | 更新时间 |

### airdrop_errors表

| 字段名 | 类型 | 说明 |
|--------|------|------|
| id | INT | 主键，自增 |
| airdrop_id | INT | 关联的空投记录ID |
| error_type | VARCHAR(50) | 错误类型 |
| error_message | TEXT | 错误消息 |
| retry_count | INT | 重试次数 |
| created_at | TIMESTAMP | 创建时间 |

## 管理命令

安装完成后，可以使用以下命令管理服务：

```bash
# 启动服务
airdrop-start

# 停止服务
airdrop-stop

# 重启服务
airdrop-restart

# 查看状态
airdrop-status

# 查看实时日志
airdrop-logs

# 测试模式（只运行一次扫描）
cd /opt/airdrop && python3 main.py --test
```

## 工作流程

1. **扫描阶段**: 服务定期扫描 `airdrop` 表中 `aflag=0` 的记录
2. **余额检查**: 检查发送账号的BNB和代币余额是否足够
3. **发送交易**: 调用代币合约的 `transfer` 方法发送代币
4. **状态更新**: 发送成功后立即更新 `aflag=1`，防止重复发送
5. **交易确认**: 后台线程持续检查已发送交易的确认状态
6. **状态完成**: 交易确认后更新 `aflag=2`

## 安全机制

### 防重复发送
- 发送交易后立即更新数据库状态
- 如果状态更新失败，立即停止程序
- 使用数据库行锁防止并发问题

### 余额保护
- 发送前检查BNB余额（用于支付gas费）
- 发送前检查代币余额
- 余额不足时跳过发送并记录错误

### 重试机制
- 支持最大重试次数限制
- 重试间隔可配置
- 达到最大重试次数后记录错误

### 错误处理
- 详细的错误日志记录
- 支持邮件告警（需配置SMTP）
- 错误统计和监控

## 监控和日志

### 日志文件
- 主日志：`/var/log/airdrop/airdrop.log`
- 系统日志：`journalctl -u airdrop.service`

### 监控指标
- 待发送记录数量
- 发送成功率
- 错误类型统计
- 服务运行状态

### 健康检查
```bash
# 检查服务状态
airdrop-status

# 检查数据库连接
cd /opt/airdrop && python3 -c "from database import DatabaseManager; db = DatabaseManager(); print('OK' if db.connect() else 'FAILED')"

# 检查区块链连接
cd /opt/airdrop && python3 -c "from blockchain import BlockchainManager; bc = BlockchainManager(); print('OK' if bc.initialize() else 'FAILED')"
```

## 故障排除

### 常见问题

1. **服务启动失败**
   - 检查配置文件是否正确
   - 检查数据库连接
   - 检查私钥格式

2. **代币发送失败**
   - 检查账号余额
   - 检查RPC节点连接
   - 检查gas价格设置

3. **数据库连接失败**
   - 检查数据库服务状态
   - 检查用户权限
   - 检查网络连接

### 日志分析

```bash
# 查看错误日志
grep "ERROR" /var/log/airdrop/airdrop.log

# 查看发送记录
grep "代币发送成功" /var/log/airdrop/airdrop.log

# 查看余额检查
grep "余额" /var/log/airdrop/airdrop.log
```

## 配置说明

### 扫描间隔调整
- `MIN_SCAN_INTERVAL`: 最小扫描间隔（秒）
- `MAX_SCAN_INTERVAL`: 最大扫描间隔（秒）
- `DEFAULT_SCAN_INTERVAL`: 默认扫描间隔（秒）

服务会根据待处理记录数量自动调整扫描间隔：
- 无待处理记录时，逐渐延长间隔
- 待处理记录较多时，缩短间隔

### Gas配置
- `GAS_LIMIT`: Gas限制
- `GAS_PRICE_GWEI`: Gas价格（Gwei）

### 批量处理
- `BATCH_SIZE`: 每次处理的记录数量

## 开发说明

### 项目结构
```
bnb-airdrop-service/
├── main.py              # 主程序入口
├── config.py            # 配置管理
├── database.py          # 数据库操作
├── blockchain.py        # 区块链交互
├── airdrop_service.py   # 空投服务核心
├── error_handler.py     # 错误处理
├── requirements.txt     # Python依赖
├── airdrop.service      # systemd服务文件
├── install.sh           # 安装脚本
├── env.example          # 环境变量模板
└── README.md           # 说明文档
```

### 扩展开发
- 支持其他区块链网络
- 添加更多通知方式
- 实现Web管理界面
- 添加更多监控指标

## 许可证

本项目采用 GPL-3.0 许可证。详情请参阅 [LICENSE](LICENSE) 文件。

## 贡献

欢迎提交Issue和Pull Request来改进这个项目。

## 免责声明

本软件仅供学习和研究使用。使用本软件进行代币空投时，请确保：
1. 遵守当地法律法规
2. 获得必要的授权
3. 充分测试后再用于生产环境
4. 妥善保管私钥和敏感信息

作者不对使用本软件造成的任何损失承担责任。

## 联系方式

如有问题或建议，请通过以下方式联系：
- 提交GitHub Issue
- 发送邮件至：your-email@example.com

---

**注意**: 请在生产环境使用前充分测试，并确保理解所有配置参数的含义。
