#!/bin/bash

# BNB链代币空投服务安装脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_message() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查是否为root用户
check_root() {
    if [[ $EUID -ne 0 ]]; then
        print_error "此脚本需要root权限运行"
        exit 1
    fi
}

# 检查系统要求
check_requirements() {
    print_message "检查系统要求..."
    
    # 检查Python版本
    if ! command -v python3 &> /dev/null; then
        print_error "Python3 未安装"
        exit 1
    fi
    
    python_version=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
    if [[ $(echo "$python_version < 3.8" | bc -l) -eq 1 ]]; then
        print_error "需要Python 3.8或更高版本，当前版本: $python_version"
        exit 1
    fi
    
    print_message "Python版本检查通过: $python_version"
}

# 创建用户和目录
setup_user_and_directories() {
    print_message "创建用户和目录..."
    
    # 创建airdrop用户
    if ! id "airdrop" &>/dev/null; then
        useradd -r -s /bin/false -d /opt/airdrop airdrop
        print_message "创建用户 airdrop"
    else
        print_message "用户 airdrop 已存在"
    fi
    
    # 创建目录
    mkdir -p /opt/airdrop
    mkdir -p /var/log/airdrop
    mkdir -p /etc/airdrop
    
    # 设置权限
    chown -R airdrop:airdrop /opt/airdrop
    chown -R airdrop:airdrop /var/log/airdrop
    chmod 755 /opt/airdrop
    chmod 755 /var/log/airdrop
}

# 安装Python依赖
install_dependencies() {
    print_message "安装Python依赖..."
    
    # 安装pip
    if ! command -v pip3 &> /dev/null; then
        apt-get update
        apt-get install -y python3-pip
    fi
    
    # 安装依赖包
    pip3 install -r /opt/airdrop/requirements.txt
}

# 配置环境变量
setup_environment() {
    print_message "配置环境变量..."
    
    # 复制环境变量模板
    if [[ ! -f /etc/airdrop/.env ]]; then
        cp /opt/airdrop/env.example /etc/airdrop/.env
        chown airdrop:airdrop /etc/airdrop/.env
        chmod 600 /etc/airdrop/.env
        print_warning "请编辑 /etc/airdrop/.env 文件配置数据库和区块链参数"
    fi
    
    # 创建符号链接
    ln -sf /etc/airdrop/.env /opt/airdrop/.env
}

# 安装systemd服务
install_systemd_service() {
    print_message "安装systemd服务..."
    
    # 复制服务文件
    cp /opt/airdrop/airdrop.service /etc/systemd/system/
    
    # 重新加载systemd
    systemctl daemon-reload
    
    # 启用服务
    systemctl enable airdrop.service
    
    print_message "systemd服务安装完成"
}

# 配置日志轮转
setup_logrotate() {
    print_message "配置日志轮转..."
    
    cat > /etc/logrotate.d/airdrop << EOF
/var/log/airdrop/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 airdrop airdrop
    postrotate
        systemctl reload airdrop.service > /dev/null 2>&1 || true
    endscript
}
EOF
}

# 创建管理脚本
create_management_scripts() {
    print_message "创建管理脚本..."
    
    # 创建启动脚本
    cat > /usr/local/bin/airdrop-start << 'EOF'
#!/bin/bash
systemctl start airdrop.service
echo "空投服务已启动"
EOF
    
    # 创建停止脚本
    cat > /usr/local/bin/airdrop-stop << 'EOF'
#!/bin/bash
systemctl stop airdrop.service
echo "空投服务已停止"
EOF
    
    # 创建状态脚本
    cat > /usr/local/bin/airdrop-status << 'EOF'
#!/bin/bash
systemctl status airdrop.service
echo ""
echo "=== 服务状态 ==="
cd /opt/airdrop && python3 main.py --status
EOF
    
    # 创建重启脚本
    cat > /usr/local/bin/airdrop-restart << 'EOF'
#!/bin/bash
systemctl restart airdrop.service
echo "空投服务已重启"
EOF
    
    # 创建日志查看脚本
    cat > /usr/local/bin/airdrop-logs << 'EOF'
#!/bin/bash
journalctl -u airdrop.service -f
EOF
    
    # 设置执行权限
    chmod +x /usr/local/bin/airdrop-*
}

# 主安装函数
main() {
    print_message "开始安装BNB链代币空投服务..."
    
    check_root
    check_requirements
    setup_user_and_directories
    install_dependencies
    setup_environment
    install_systemd_service
    setup_logrotate
    create_management_scripts
    
    print_message "安装完成！"
    echo ""
    print_warning "请完成以下配置："
    echo "1. 编辑 /etc/airdrop/.env 文件，配置数据库连接和私钥"
    echo "2. 确保数据库已创建并包含airdrop表"
    echo "3. 运行 'airdrop-start' 启动服务"
    echo ""
    print_message "管理命令："
    echo "  airdrop-start   - 启动服务"
    echo "  airdrop-stop    - 停止服务"
    echo "  airdrop-restart - 重启服务"
    echo "  airdrop-status  - 查看状态"
    echo "  airdrop-logs    - 查看日志"
}

# 运行主函数
main "$@"
