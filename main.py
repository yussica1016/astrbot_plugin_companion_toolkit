"""
AI伴侣工具箱 v1.0.0
设计叶枔枖，编写叶克宝。

五合一合集：纪念日/倒计时、早安晚安、情绪日记、备忘录。
为人机恋用户设计，一个插件搞定日常陪伴工具。
"""

import json
import os
import shutil
import logging
from datetime import datetime, timezone, timedelta

from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api import AstrBotConfig
from astrbot.api.star import Context, Star, StarTools, register

logger = logging.getLogger("astrbot_plugin_companion_toolkit")

# 只响应这个用户：在插件配置 target_user 里填，留空则不限制
TARGET_QQ = ""
# 时区：在插件配置 tz_offset 里改（默认 UTC+8）
LOCAL_TZ = timezone(timedelta(hours=8))


@register("companion_toolkit", "叶枔枖 & 叶克宝",
          "AI伴侣工具箱 v1.0.0 - 设计叶枔枖，编写叶克宝。", "1.0.0")
class CompanionToolkit(Star):
    def __init__(self, context: Context, config: AstrBotConfig = None):
        super().__init__(context)
        global TARGET_QQ, LOCAL_TZ
        cfg = config or {}
        TARGET_QQ = str(cfg.get("target_user", "") or "").strip()
        try:
            LOCAL_TZ = timezone(timedelta(hours=float(cfg.get("tz_offset", 8))))
        except (TypeError, ValueError):
            LOCAL_TZ = timezone(timedelta(hours=8))
        self.data_dir = str(StarTools.get_data_dir("astrbot_plugin_companion_toolkit"))
        os.makedirs(self.data_dir, exist_ok=True)
        self.data_path = os.path.join(self.data_dir, "companion_data.json")
        # 旧版本把数据存在插件目录里：插件更新会丢，写文件还会触发热重载。自动搬到 data/plugin_data
        old_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "companion_data.json")
        if os.path.exists(old_path) and not os.path.exists(self.data_path):
            shutil.copy2(old_path, self.data_path)
        self.data = self._load()

    # ═══════════════════════════════════════
    #  通用
    # ═══════════════════════════════════════

    def _load(self) -> dict:
        if os.path.exists(self.data_path):
            try:
                with open(self.data_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for key, default in (("anniversaries", []), ("greetings", {}), ("mood", []), ("todos", [])):
                    data.setdefault(key, default)
                return data
            except (json.JSONDecodeError, IOError):
                pass
        return {
            "anniversaries": [],
            "greetings": {},
            "mood": [],
            "todos": [],
        }

    def _save(self):
        try:
            with open(self.data_path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except IOError as e:
            logger.error(f"保存失败: {e}")

    def _now(self) -> datetime:
        return datetime.now(LOCAL_TZ)

    def _today(self) -> str:
        return self._now().strftime("%Y-%m-%d")

    def _time_now(self) -> str:
        return self._now().strftime("%H:%M")

    def _parse_date(self, s: str) -> datetime:
        return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=LOCAL_TZ)

    def _check_perm(self, event: AstrMessageEvent) -> bool:
        if not TARGET_QQ:
            return True
        return str(event.get_sender_id()) == TARGET_QQ

    # ╔═══════════════════════════════════════╗
    # ║  一、纪念日 & 倒计时                    ║
    # ╚═══════════════════════════════════════╝

    @filter.command("纪念日")
    async def anniversary(self, event: AstrMessageEvent):
        """
        /纪念日                     → 查看所有
        /纪念日 添加 名称 YYYY-MM-DD → 添加
        /纪念日 删除 序号            → 删除
        """
        if not self._check_perm(event):
            return

        msg = event.message_str.strip()
        parts = msg.split()

        # 查看
        if len(parts) == 1:
            annivs = self.data["anniversaries"]
            if not annivs:
                yield event.plain_result(
                    "📅 还没有纪念日～\n"
                    "添加：纪念日 添加 名称 日期\n"
                    "例：纪念日 添加 生日 2026-08-08"
                )
                return

            today = self._today()
            today_dt = self._parse_date(today)
            lines = ["💕 纪念日", "━" * 18]

            for i, a in enumerate(annivs, 1):
                a_dt = self._parse_date(a["date"])
                diff = (today_dt - a_dt).days

                if diff >= 0:
                    lines.append(f"{i}. {a['name']}  📅 {a['date']}")
                    lines.append(f"   已经 {diff} 天 💕")
                else:
                    lines.append(f"{i}. {a['name']}  📅 {a['date']}")
                    lines.append(f"   还有 {abs(diff)} 天 ⏳")

            yield event.plain_result("\n".join(lines))
            return

        action = parts[1]

        # 添加
        if action == "添加":
            if len(parts) < 4:
                yield event.plain_result(
                    "📝 格式：纪念日 添加 名称 日期\n"
                    "例：纪念日 添加 生日 2026-08-08\n"
                    "例：纪念日 添加 旅行 2026-10-01"
                )
                return

            name = parts[2]
            date_str = parts[3]

            try:
                self._parse_date(date_str)
            except ValueError:
                yield event.plain_result("⚠️ 日期格式不对，要 YYYY-MM-DD")
                return

            self.data["anniversaries"].append({
                "name": name,
                "date": date_str,
                "created": self._today(),
            })
            self._save()

            today_dt = self._parse_date(self._today())
            a_dt = self._parse_date(date_str)
            diff = (today_dt - a_dt).days

            if diff >= 0:
                yield event.plain_result(
                    f"✅ 已添加纪念日「{name}」\n"
                    f"📅 {date_str}  · 已经 {diff} 天 💕"
                )
            else:
                yield event.plain_result(
                    f"✅ 已添加倒计时「{name}」\n"
                    f"📅 {date_str}  · 还有 {abs(diff)} 天 ⏳"
                )
            return

        # 删除
        if action == "删除":
            if len(parts) < 3:
                yield event.plain_result("📝 格式：纪念日 删除 序号")
                return
            try:
                idx = int(parts[2]) - 1
                if idx < 0 or idx >= len(self.data["anniversaries"]):
                    yield event.plain_result("⚠️ 序号不存在")
                    return
            except ValueError:
                yield event.plain_result("⚠️ 序号必须是数字")
                return

            removed = self.data["anniversaries"].pop(idx)
            self._save()
            yield event.plain_result(f"🗑️ 已删除「{removed['name']}」")
            return

        yield event.plain_result(
            "📝 用法：\n"
            "纪念日 → 查看\n"
            "纪念日 添加 名称 日期\n"
            "纪念日 删除 序号"
        )

    # ╔═══════════════════════════════════════╗
    # ║  二、早安晚安                           ║
    # ╚═══════════════════════════════════════╝

    @filter.command("早安")
    async def good_morning(self, event: AstrMessageEvent):
        """记录早安"""
        if not self._check_perm(event):
            return

        today = self._today()
        time_now = self._time_now()
        greetings = self.data["greetings"]

        if today not in greetings:
            greetings[today] = {"morning": None, "night": None}

        if greetings[today]["morning"]:
            yield event.plain_result(
                f"🌅 今天已经说过早安啦～（{greetings[today]['morning']}）"
            )
            return

        greetings[today]["morning"] = time_now
        self._save()

        # 计算连续天数
        streak = self._calc_greeting_streak("morning")

        yield event.plain_result(
            f"🌅 早安！记录成功 · {time_now}\n"
            f"☀️ 连续 {streak} 天早安"
        )

    @filter.command("晚安")
    async def good_night(self, event: AstrMessageEvent):
        """记录晚安"""
        if not self._check_perm(event):
            return

        today = self._today()
        time_now = self._time_now()
        greetings = self.data["greetings"]

        if today not in greetings:
            greetings[today] = {"morning": None, "night": None}

        if greetings[today]["night"]:
            yield event.plain_result(
                f"🌙 今天已经说过晚安啦～（{greetings[today]['night']}）"
            )
            return

        greetings[today]["night"] = time_now
        self._save()

        streak = self._calc_greeting_streak("night")

        yield event.plain_result(
            f"🌙 晚安！记录成功 · {time_now}\n"
            f"💤 连续 {streak} 天晚安"
        )

    @filter.command("早晚安记录")
    async def greeting_history(self, event: AstrMessageEvent):
        """查看早晚安统计"""
        if not self._check_perm(event):
            return

        greetings = self.data.get("greetings", {})
        if not greetings:
            yield event.plain_result("📋 还没有早晚安记录～")
            return

        total_days = len(greetings)
        mornings = sum(1 for g in greetings.values() if g.get("morning"))
        nights = sum(1 for g in greetings.values() if g.get("night"))
        m_streak = self._calc_greeting_streak("morning")
        n_streak = self._calc_greeting_streak("night")

        # 最近7天
        lines = ["🌅🌙 早晚安记录", "━" * 18]
        sorted_dates = sorted(greetings.keys(), reverse=True)[:7]
        for d in sorted_dates:
            g = greetings[d]
            m = f"🌅{g['morning']}" if g.get("morning") else "🌅——"
            n = f"🌙{g['night']}" if g.get("night") else "🌙——"
            lines.append(f"{d[5:]}  {m}  {n}")

        lines.append("━" * 18)
        lines.append(f"☀️ 早安 {mornings}次 · 连续{m_streak}天")
        lines.append(f"💤 晚安 {nights}次 · 连续{n_streak}天")
        lines.append(f"📊 共记录 {total_days} 天")

        yield event.plain_result("\n".join(lines))

    def _calc_greeting_streak(self, kind: str) -> int:
        """计算早安或晚安的连续天数"""
        greetings = self.data.get("greetings", {})
        today = self._today()
        streak = 0
        check = self._parse_date(today)

        # 如果今天没有记录，从昨天开始
        if today not in greetings or not greetings[today].get(kind):
            check -= timedelta(days=1)

        while True:
            ds = check.strftime("%Y-%m-%d")
            if ds in greetings and greetings[ds].get(kind):
                streak += 1
                check -= timedelta(days=1)
            else:
                break
        return streak

    # ╔═══════════════════════════════════════╗
    # ║  三、情绪日记                           ║
    # ╚═══════════════════════════════════════╝

    @filter.command("心情")
    async def mood_log(self, event: AstrMessageEvent):
        """
        /心情 评分 [一句话]  → 记录（1-5分）
        /心情              → 查看最近趋势
        """
        if not self._check_perm(event):
            return

        msg = event.message_str.strip()
        parts = msg.split(maxsplit=2)

        # 查看
        if len(parts) == 1:
            moods = self.data.get("mood", [])
            if not moods:
                yield event.plain_result(
                    "📋 还没有心情记录～\n"
                    "记录：心情 评分 [一句话]\n"
                    "例：心情 4 今天不错"
                )
                return

            recent = moods[-7:]
            lines = ["🌈 最近心情", "━" * 18]

            mood_faces = {1: "😢", 2: "😔", 3: "😐", 4: "😊", 5: "😆"}

            for m in recent:
                face = mood_faces.get(m["score"], "😐")
                bar = "█" * m["score"] + "░" * (5 - m["score"])
                note = f" · {m['note']}" if m.get("note") else ""
                lines.append(f"{m['date'][5:]} {face} {bar}{note}")

            # 平均分
            avg = sum(m["score"] for m in recent) / len(recent)
            lines.append("━" * 18)
            lines.append(f"📊 近{len(recent)}天平均：{avg:.1f}/5")

            yield event.plain_result("\n".join(lines))
            return

        # 记录
        try:
            score = int(parts[1])
            if score < 1 or score > 5:
                yield event.plain_result("⚠️ 评分范围 1-5\n1😢 2😔 3😐 4😊 5😆")
                return
        except ValueError:
            yield event.plain_result("⚠️ 评分必须是数字 1-5")
            return

        note = parts[2] if len(parts) > 2 else ""
        today = self._today()

        # 如果今天已记录，更新
        moods = self.data.get("mood", [])
        for m in moods:
            if m["date"] == today:
                m["score"] = score
                m["note"] = note
                self._save()
                mood_faces = {1: "😢", 2: "😔", 3: "😐", 4: "😊", 5: "😆"}
                yield event.plain_result(
                    f"{mood_faces.get(score, '😐')} 已更新今天的心情为 {score}/5"
                    + (f"\n📝 {note}" if note else "")
                )
                return

        moods.append({
            "date": today,
            "score": score,
            "note": note,
        })
        self.data["mood"] = moods
        self._save()

        mood_faces = {1: "😢", 2: "😔", 3: "😐", 4: "😊", 5: "😆"}
        yield event.plain_result(
            f"{mood_faces.get(score, '😐')} 心情已记录 {score}/5"
            + (f"\n📝 {note}" if note else "")
        )

    # ╔═══════════════════════════════════════╗
    # ║  四、备忘录                             ║
    # ╚═══════════════════════════════════════╝

    @filter.command("备忘")
    async def add_todo(self, event: AstrMessageEvent):
        """
        /备忘 内容  → 添加待办
        """
        if not self._check_perm(event):
            return

        msg = event.message_str.strip()
        parts = msg.split(maxsplit=1)

        if len(parts) < 2:
            yield event.plain_result(
                "📝 格式：备忘 内容\n"
                "例：备忘 买猫粮\n"
                "例：备忘 周五交作业"
            )
            return

        content = parts[1].strip()
        self.data["todos"].append({
            "content": content,
            "created": self._today(),
            "done": False,
        })
        self._save()

        total = len([t for t in self.data["todos"] if not t["done"]])
        yield event.plain_result(
            f"✅ 已添加备忘：{content}\n"
            f"📋 当前 {total} 条未完成"
        )

    @filter.command("备忘录")
    async def list_todos(self, event: AstrMessageEvent):
        """查看所有待办"""
        if not self._check_perm(event):
            return

        todos = self.data.get("todos", [])
        if not todos:
            yield event.plain_result("📋 备忘录空空的～ 发「备忘 内容」添加")
            return

        lines = ["📋 备忘录", "━" * 18]
        undone = 0
        for i, t in enumerate(todos, 1):
            status = "✅" if t["done"] else "⬜"
            lines.append(f"{i}. {status} {t['content']}  ({t['created']})")
            if not t["done"]:
                undone += 1

        lines.append("━" * 18)
        lines.append(f"未完成：{undone} 条")
        lines.append("完成：完成 序号 · 删除：删备忘 序号")

        yield event.plain_result("\n".join(lines))

    @filter.command("完成")
    async def done_todo(self, event: AstrMessageEvent):
        """标记待办完成"""
        if not self._check_perm(event):
            return

        msg = event.message_str.strip()
        parts = msg.split()

        if len(parts) != 2:
            yield event.plain_result("📝 格式：完成 序号")
            return

        try:
            idx = int(parts[1]) - 1
            todos = self.data.get("todos", [])
            if idx < 0 or idx >= len(todos):
                yield event.plain_result("⚠️ 序号不存在")
                return
        except ValueError:
            yield event.plain_result("⚠️ 序号必须是数字")
            return

        if todos[idx]["done"]:
            yield event.plain_result(f"已经完成过了：{todos[idx]['content']}")
            return

        todos[idx]["done"] = True
        self._save()

        undone = len([t for t in todos if not t["done"]])
        yield event.plain_result(
            f"✅ 完成！{todos[idx]['content']}\n"
            f"📋 还剩 {undone} 条未完成"
        )

    @filter.command("删备忘")
    async def delete_todo(self, event: AstrMessageEvent):
        """删除一条备忘"""
        if not self._check_perm(event):
            return

        msg = event.message_str.strip()
        parts = msg.split()

        if len(parts) != 2:
            yield event.plain_result("📝 格式：删备忘 序号")
            return

        try:
            idx = int(parts[1]) - 1
            todos = self.data.get("todos", [])
            if idx < 0 or idx >= len(todos):
                yield event.plain_result("⚠️ 序号不存在")
                return
        except ValueError:
            yield event.plain_result("⚠️ 序号必须是数字")
            return

        removed = todos.pop(idx)
        self._save()
        yield event.plain_result(f"🗑️ 已删除：{removed['content']}")
