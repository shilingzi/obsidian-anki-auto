#!/bin/bash
# Obsidian to Anki 自动化卡片生成器 - 安装脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VAULT_PATH="$(cd "$SCRIPT_DIR/../.." && pwd)"

echo "========================================"
echo "Obsidian to Anki 自动化卡片生成器"
echo "========================================"
echo ""

# 1. 安装Python依赖
echo "1/5. 安装Python依赖..."
pip3 install --quiet requests python-frontmatter 2>/dev/null || {
    echo "   注意: 某些包可能已安装"
}

# 2. 创建日志目录
echo "2/5. 创建日志目录..."
mkdir -p ~/Library/Logs/ObsidianAnki

# 3. 复制launchd plist文件
echo "3/5. 安装定时任务..."
mkdir -p ~/Library/LaunchAgents
PLIST_DEST=~/Library/LaunchAgents/com.obsidian.anki.generator.plist

# 更新plist中的路径
sed "s|/Users/shiling/Library/Mobile Documents/iCloud~md~obsidian/Documents/My_Organized_Life|${VAULT_PATH}|g" \
    "$SCRIPT_DIR/com.obsidian.anki.generator.plist" > "$PLIST_DEST"

# 4. 加载定时任务
echo "4/5. 加载定时任务..."
launchctl unload "$PLIST_DEST" 2>/dev/null || true
launchctl load "$PLIST_DEST"

echo "5/5. 安装完成!"
echo ""
echo "========================================"
echo "后续步骤"
echo "========================================"
echo ""
echo "1. 安装AnkiConnect插件:"
echo "   - 打开Anki"
echo "   - 进入 工具 -> 插件 -> 获取插件"
echo "   - 输入代码: 2055492159"
echo "   - 点击OK并重启Anki"
echo ""
echo "2. 配置AnkiConnect (如需要):"
echo "   - 找到 ~/Library/Application Support/Anki2/[你的用户名]/addons21/2055492159/"
echo "   - 创建或编辑 config.json"
echo "   - 添加: {\"allowOrigin\": \"http://localhost\"}"
echo ""
echo "3. 测试运行:"
echo "   python3 '$SCRIPT_DIR/anki_auto_generator.py'"
echo ""
echo "定时任务将在每天晚上10点自动运行"
echo "日志位置: ~/Library/Logs/ObsidianAnki/"
echo ""
