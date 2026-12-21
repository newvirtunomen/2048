#!/usr/bin/env python3
"""One-click diagnostic script to test Telegram feedback push and auto-detect TELEGRAM_CHAT_ID."""

import datetime
import server


def main():
    token, chat_id, proxy = server.get_telegram_config()
    if not token or token.startswith("你的"):
        print("尚未配置 TELEGRAM_BOT_TOKEN！请先在 .env 文件中填入从 @BotFather 获取的 Token。")
        return

    opener = server.build_tg_opener(proxy)
    target_id = chat_id or server.discover_telegram_chat_id(token, opener)
    if not target_id:
        print("已检测到 Token，但尚未找到你的 Chat ID。请先在 Telegram 里打开你的机器人并发送一条 /start，然后再运行本脚本（或在 .env 中手动填入 TELEGRAM_CHAT_ID）。")
        return

    print(f"目标 Chat ID: {target_id}，正在发送测试反馈消息...")
    server.push_feedback_to_telegram({
        "id": "test01",
        "category": "连通性测试",
        "contact": "系统自检",
        "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "message": "恭喜！2048 玩家意见反馈已成功接入你的 Telegram，之后所有玩家提交的反馈都会实时推送到这里。",
    })
    print("发送完成！请查看你的 Telegram 消息（如未收到可检查 server.log 中的 [Telegram] 日志，确认是否需要配置 TELEGRAM_PROXY）。")


if __name__ == "__main__":
    main()
