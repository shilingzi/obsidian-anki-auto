# Obsidian to Anki 自动化卡片生成器

自动将Obsidian笔记转换成Anki复习卡片，让每天的学习变成第二天的复习材料。

## 功能特点

- 🔍 自动扫描最近修改的Markdown文件
- 🎯 智能提取知识点，生成问答卡片
- 📚 支持多种笔记格式（标准Markdown、演讲稿、课堂笔记）
- ⚡ 通过AnkiConnect自动导入到Anki
- 🏷️ 自动添加来源标签，方便追溯

## 快速开始

### 1. 安装依赖

```bash
pip3 install requests python-frontmatter
```

### 2. 安装AnkiConnect插件

1. 打开Anki
2. 进入 `工具` -> `插件` -> `获取插件`
3. 输入代码: `2055492159`
4. 点击 `OK` 并重启Anki

### 3. 配置

编辑 `config.json` 文件：

```json
{
  "vault_path": "/path/to/your/obsidian/vault",
  "watch_dirs": ["00_WorkBench"],
  "anki_connect_url": "http://localhost:8765",
  "deck_name": "Obsidian::每日学习",
  "note_type": "问答题",
  "hours_threshold": 24,
  "tags": ["obsidian-auto", "daily-review"]
}
```

### 4. 运行

```bash
# 正式运行（导入到Anki）
python3 anki_auto_generator.py

# 测试模式（只预览，不导入）
python3 anki_auto_generator.py --test
```

## 配置说明

| 参数 | 说明 |
|-----|------|
| `vault_path` | Obsidian vault的绝对路径 |
| `watch_dirs` | 要监控的目录列表（相对于vault路径） |
| `deck_name` | Anki牌组名称 |
| `note_type` | Anki笔记类型（中文版用"问答题"） |
| `hours_threshold` | 只处理最近N小时修改的文件 |
| `tags` | 添加到卡片的标签 |

## 支持的笔记格式

### 标准Markdown
```markdown
# 标题
内容段落...
```

### 演讲稿格式
```markdown
**演讲者 时间戳**
演讲内容...
```

### 普通段落
```markdown
直接的内容段落...
```

## 工作流程

```
每天学习 → 在Obsidian记笔记 → 运行脚本 → 打开Anki复习
```

## 使用建议

1. **每天运行一次**：学完习后运行脚本，第二天复习
2. **定期整理**：删除不需要的卡片，调整笔记格式
3. **自定义提取规则**：根据笔记风格修改`generate_question_from_content`函数

## 常见问题

**Q: AnkiConnect连接失败？**
A: 确保Anki正在运行，且AnkiConnect插件已安装

**Q: 没有生成卡片？**
A: 检查最近24小时是否有修改过笔记，或减小`hours_threshold`值

**Q: 卡片质量不满意？**
A: 调整笔记格式，使用更清晰的段落结构

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！
