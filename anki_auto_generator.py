#!/usr/bin/env python3
"""
Obsidian to Anki 自动化卡片生成器
功能：
1. 扫描指定目录中最近修改的Markdown文件
2. 使用AI提取关键知识点
3. 通过AnkiConnect API自动导入到Anki
"""

import os
import sys
import json
import time
import requests
from datetime import datetime, timedelta
from pathlib import Path
import frontmatter
import re

# ==================== 配置加载 ====================
def load_config():
    """加载配置文件"""
    script_dir = Path(__file__).parent
    config_file = script_dir / "config.json"

    if config_file.exists():
        with open(config_file, 'r', encoding='utf-8') as f:
            config = json.load(f)
        # 转换路径为Path对象
        config["vault_path"] = Path(config["vault_path"])
    else:
        # 默认配置
        config = {
            "vault_path": Path.cwd(),
            "watch_dirs": ["."],
            "anki_connect_url": "http://localhost:8765",
            "deck_name": "Obsidian::每日学习",
            "note_type": "问答题",
            "hours_threshold": 24,
            "tags": ["obsidian-auto", "daily-review"]
        }
        # 创建默认配置文件
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump({k: str(v) if isinstance(v, Path) else v for k, v in config.items()}, f, indent=2, ensure_ascii=False)
        print(f"已创建默认配置文件: {config_file}")
        print(f"请编辑配置文件后重新运行")

    return config

CONFIG = load_config()
CONFIG["test_mode"] = "--test" in sys.argv
CONFIG["max_cards"] = 10 if "--test" in sys.argv else None

# AnkiConnect API请求封装
def anki_request(action, **params):
    """向AnkiConnect发送请求"""
    payload = {
        "action": action,
        "version": 6,
        "params": params
    }
    try:
        response = requests.post(CONFIG["anki_connect_url"], json=payload, timeout=10)
        response.raise_for_status()
        result = response.json()
        if result.get("error") is not None:
            print(f"AnkiConnect错误: {result['error']}")
            return None
        return result.get("result")
    except Exception as e:
        print(f"AnkiConnect连接失败: {e}")
        print("请确保：")
        print("1. Anki正在运行")
        print("2. 已安装AnkiConnect插件")
        print("3. AnkiConnect允许本地连接（AnkiWeb配置中添加了localhost:8765）")
        return None

# 检查并创建牌组
def ensure_deck_exists():
    """确保目标牌组存在"""
    deck_names = anki_request("deckNames")
    if deck_names is None:
        return False

    full_deck_name = CONFIG["deck_name"]
    if full_deck_name not in deck_names:
        print(f"创建牌组: {full_deck_name}")
        anki_request("createDeck", deck=full_deck_name)
    else:
        print(f"牌组已存在: {full_deck_name}")
    return True

# 提取笔记中的知识点
def extract_key_points(content, title):
    """
    从Markdown内容中提取知识点
    支持多种笔记格式：标准Markdown、演讲稿、课堂笔记等
    """
    key_points = []

    # 移除frontmatter
    post = frontmatter.loads(content)
    content_body = post.content

    # 清理内容：移除空行
    lines = [line.rstrip() for line in content_body.split('\n') if line.strip()]
    content_body = '\n'.join(lines)

    # 检测内容类型
    has_markdown_headings = bool(re.search(r'^#{1,3}\s+', content_body, re.MULTILINE))
    has_speaker_markers = bool(re.search(r'^\*\*.*?\*\*', content_body, re.MULTILINE))

    if has_speaker_markers and not has_markdown_headings:
        # 演讲稿格式：按演讲者分段
        key_points.extend(extract_from_transcript(content_body, title))
    elif has_markdown_headings:
        # 标准Markdown格式：按标题分段
        key_points.extend(extract_from_markdown(content_body, title))
    else:
        # 普通段落格式
        key_points.extend(extract_from_paragraphs(content_body, title))

    return key_points

def extract_from_transcript(content, title):
    """从演讲稿格式提取卡片"""
    cards = []

    # 按演讲者分段
    # 匹配 **演讲者 时间戳** 格式
    segments = re.split(r'^\*\*(.+?)\*\*\s*\n', content, flags=re.MULTILINE)

    current_speaker = None
    current_timestamp = None

    for i, segment in enumerate(segments):
        if i % 2 == 1:  # 这是演讲者信息
            parts = segment.split()
            if parts:
                current_speaker = parts[0]
                # 提取时间戳
                time_match = re.search(r'(\d+:\d+)', segment)
                current_timestamp = time_match.group(1) if time_match else ""
        else:  # 这是演讲内容
            if not segment.strip():
                continue

            # 清理内容
            clean_content = segment.strip()
            clean_content = re.sub(r'^\d+→', '', clean_content, flags=re.MULTILINE)  # 移除行号
            clean_content = re.sub(r'\*\*', '', clean_content)  # 移除加粗标记

            # 分段处理
            paragraphs = split_into_paragraphs(clean_content)

            for para in paragraphs:
                if len(para) < 30 or len(para) > 500:
                    continue

                # 从内容中提取关键概念作为问题
                question = generate_question_from_content(para, current_speaker or title)

                cards.append({
                    "question": question,
                    "answer": para,
                    "source": f"{title} ({current_timestamp or ''})".strip()
                })

    return cards

def extract_from_markdown(content, title):
    """从标准Markdown格式提取卡片"""
    cards = []

    # 按标题分割
    sections = re.split(r'^#{1,3}\s+(.+)$', content, flags=re.MULTILINE)

    current_section = "引言"
    section_content = []

    for i, part in enumerate(sections):
        if i % 2 == 1:  # 这是标题
            if section_content:
                cards.extend(generate_cards_from_content(
                    "".join(section_content), current_section, title
                ))
            current_section = part.strip()
            section_content = []
        else:  # 这是内容
            section_content.append(part)

    # 处理最后一个section
    if section_content:
        cards.extend(generate_cards_from_content(
            "".join(section_content), current_section, title
        ))

    return cards

def extract_from_paragraphs(content, title):
    """从普通段落格式提取卡片"""
    return generate_cards_from_content(content, title, title)

def generate_cards_from_content(content, section_title, source_file):
    """从内容块生成卡片"""
    cards = []

    # 移除代码块
    content = re.sub(r'```[\s\S]*?```', '', content)

    # 分段
    paragraphs = split_into_paragraphs(content)

    for para in paragraphs:
        if len(para) < 30 or len(para) > 500:
            continue

        question = generate_question_from_content(para, section_title)

        cards.append({
            "question": question,
            "answer": para,
            "source": f"{source_file} > {section_title}"
        })

        # 长段落拆分
        if len(para) > 200:
            sentences = re.split(r'[。！？.!?]', para)
            sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 20]

            for sentence in sentences[:2]:  # 最多取2个句子
                if len(sentence) > 30:
                    cards.append({
                        "question": f"关于「{section_title}」，请详细解释以下内容",
                        "answer": sentence,
                        "source": f"{source_file} > {section_title}"
                    })

    return cards

def split_into_paragraphs(content):
    """将内容分割成段落"""
    # 先按双换行符分割
    paragraphs = re.split(r'\n\n+', content)

    result = []
    for para in paragraphs:
        para = para.strip()
        if para:
            # 如果段落太长，尝试按句子分割
            if len(para) > 300:
                sentences = re.split(r'[。！？.!?]\s+', para)
                current = ""
                for sent in sentences:
                    if len(current) + len(sent) < 300:
                        current += (sent + "。" if sent and not sent.endswith(('.', '。', '!', '！', '？', '?')) else sent)
                    else:
                        if current:
                            result.append(current.strip())
                        current = sent + "。" if sent else ""
                if current:
                    result.append(current.strip())
            else:
                result.append(para)

    return [p for p in result if len(p) >= 30]

def generate_question_from_content(content, context):
    """根据内容生成问题"""
    # 尝试识别内容类型并生成相应问题

    # 定义相关的关键词
    definition_keywords = ['是什么', '是指', '定义为', 'definition', '是指']
    comparison_keywords = ['区别', '差异', '不同', '对比', '区别在于']
    list_keywords = ['包括', '包含', '有', '分为', '类型']
    process_keywords = ['步骤', '过程', '流程', '方法', '如何']

    if any(kw in content for kw in definition_keywords):
        return f"请解释：{context}中的定义或概念"
    elif any(kw in content for kw in comparison_keywords):
        return f"请比较：{context}中提到的区别"
    elif any(kw in content for kw in list_keywords):
        return f"请列举：{context}中包含的内容"
    elif any(kw in content for kw in process_keywords):
        return f"请描述：{context}中的过程或方法"
    else:
        return f"关于「{context}」，以下内容描述了什么？"

# 创建Anki笔记
def create_anki_note(card):
    """创建单个Anki笔记"""
    # 转义HTML特殊字符
    def escape_html(text):
        return (text.replace("&", "&amp;")
                       .replace("<", "&lt;")
                       .replace(">", "&gt;")
                       .replace('"', "&quot;")
                       .replace("'", "&apos;"))

    question = escape_html(card["question"])
    answer = escape_html(card["answer"])
    source = escape_html(card["source"])

    # 添加来源信息
    full_answer = f"{answer}<br><br><small style='color:gray'>来源: {source}</small>"

    note = {
        "deckName": CONFIG["deck_name"],
        "modelName": CONFIG["note_type"],
        "fields": {
            "正面": question,
            "背面": full_answer
        },
        "tags": CONFIG["tags"] + [datetime.now().strftime("%Y-%m-%d")]
    }

    result = anki_request("addNote", note=note)
    return result is not None

# 扫描最近的文件
def scan_recent_files():
    """扫描最近修改的文件"""
    vault_path = CONFIG["vault_path"]
    watch_dirs = CONFIG["watch_dirs"]
    hours_threshold = CONFIG["hours_threshold"]

    cutoff_time = datetime.now() - timedelta(hours=hours_threshold)
    recent_files = []

    for watch_dir in watch_dirs:
        dir_path = vault_path / watch_dir
        if not dir_path.exists():
            print(f"警告: 目录不存在 - {dir_path}")
            continue

        for md_file in dir_path.rglob("*.md"):
            # 跳过隐藏文件
            if any(part.startswith('.') for part in md_file.parts):
                continue

            # 获取修改时间
            mtime = datetime.fromtimestamp(md_file.stat().st_mtime)

            if mtime > cutoff_time:
                recent_files.append({
                    "path": md_file,
                    "relative_path": md_file.relative_to(vault_path),
                    "mtime": mtime
                })

    # 按修改时间排序
    recent_files.sort(key=lambda x: x["mtime"])
    return recent_files

# 处理单个文件
def process_file(file_info, all_cards_list=None):
    """处理单个Markdown文件"""
    try:
        with open(file_info["path"], "r", encoding="utf-8") as f:
            content = f.read()

        title = file_info["relative_path"].stem
        cards = extract_key_points(content, title)

        print(f"  从 {file_info['relative_path']} 提取了 {len(cards)} 张卡片")

        if CONFIG["test_mode"]:
            # 测试模式：收集卡片而不是发送到Anki
            if all_cards_list is not None:
                all_cards_list.extend(cards)
            return len(cards)

        success_count = 0
        for card in cards:
            if create_anki_note(card):
                success_count += 1
            time.sleep(0.1)  # 避免请求过快

        return success_count

    except Exception as e:
        print(f"  处理文件时出错: {e}")
        return 0

# 主函数
def main():
    """主函数"""
    print("=" * 50)
    if CONFIG["test_mode"]:
        print("Obsidian to Anki 自动化卡片生成器 [测试模式]")
    else:
        print("Obsidian to Anki 自动化卡片生成器")
    print("=" * 50)
    print(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"扫描目录: {', '.join(CONFIG['watch_dirs'])}")
    print(f"时间阈值: 最近{CONFIG['hours_threshold']}小时")
    if CONFIG["test_mode"]:
        print(f"最大卡片数: {CONFIG['max_cards']}")
    print()

    # 测试模式不需要检查Anki连接
    if not CONFIG["test_mode"]:
        # 检查Anki连接
        if not anki_request("version"):
            print("错误: 无法连接到AnkiConnect")
            print("请确保:")
            print("1. Anki正在运行")
            print("2. 已安装AnkiConnect插件")
            print("3. AnkiConnect配置允许本地连接")
            return 1

        # 确保牌组存在
        if not ensure_deck_exists():
            return 1

    # 扫描最近的文件
    recent_files = scan_recent_files()

    if not recent_files:
        print("没有找到最近修改的文件")
        return 0

    print(f"找到 {len(recent_files)} 个最近修改的文件:")
    for f in recent_files:
        print(f"  - {f['relative_path']} ({f['mtime'].strftime('%H:%M')})")
    print()

    # 处理文件
    total_cards = 0
    all_cards = []

    for file_info in recent_files:
        print(f"处理: {file_info['relative_path']}")
        count = process_file(file_info, all_cards if CONFIG["test_mode"] else None)
        total_cards += count
        if CONFIG["test_mode"] and CONFIG["max_cards"] and total_cards >= CONFIG["max_cards"]:
            print(f"  已达到测试模式最大卡片数限制 ({CONFIG['max_cards']})")
            break
        print()

    # 测试模式：显示预览
    if CONFIG["test_mode"] and all_cards:
        print("=" * 50)
        print("卡片预览 (前5张):")
        print("=" * 50)
        for i, card in enumerate(all_cards[:5], 1):
            print(f"\n[卡片 {i}]")
            print(f"问题: {card['question'][:100]}...")
            print(f"答案: {card['answer'][:150]}...")
            print(f"来源: {card['source']}")
        print(f"\n还有 {len(all_cards) - 5} 张卡片...")
        print()

    print("=" * 50)
    if CONFIG["test_mode"]:
        print(f"测试完成! 共生成 {total_cards} 张卡片")
        print("使用不带 --test 参数运行以实际导入到Anki")
    else:
        print(f"完成! 共添加 {total_cards} 张卡片到牌组 '{CONFIG['deck_name']}'")
    print("=" * 50)

    return 0

if __name__ == "__main__":
    exit(main())
