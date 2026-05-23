#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🍅 番茄钟桌面应用 - Pomodoro Timer
基于 customtkinter 的现代风格桌面番茄钟计时器
支持专注计时、短休息、长休息、统计功能、提示音和弹窗提醒
"""

# ==================== 依赖自动检查 ====================
try:
    import customtkinter as ctk
except ImportError:
    import subprocess
    import sys
    print("[番茄钟] 正在安装依赖 customtkinter...")
    subprocess.check_call(
        [sys.executable, "-m", "pip", "install", "customtkinter", "-q"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    print("[番茄钟] 安装完成，正在启动...")
    import customtkinter as ctk

import tkinter as tk
from tkinter import messagebox
import time
import math
import winsound
import json
import os
from datetime import datetime, date


# ==================== 样式配置 ====================
TOMATO_RED = "#FF6347"
TOMATO_DARK = "#D94535"
TOMATO_LIGHT = "#FF7E67"
TOMATO_BG = "#FFE4E1"
GREEN = "#4CAF50"
GREEN_DARK = "#388E3C"
BLUE = "#42A5F5"
BLUE_DARK = "#1E88E5"
GRAY_DARK = "#1E1E2E"
GRAY_CARD = "#2A2A3E"
GRAY_LIGHT = "#3A3A4E"
GRAY_TEXT = "#AAAAAA"
WHITE = "#FFFFFF"
YELLOW = "#FFD93D"

# ==================== 番茄钟配置 ====================
WORK_MINUTES = 25
SHORT_BREAK_MINUTES = 5
LONG_BREAK_MINUTES = 15
CYCLES_BEFORE_LONG_BREAK = 4
LONG_BREAK_CYCLES = CYCLES_BEFORE_LONG_BREAK

WINDOW_WIDTH = 420
WINDOW_HEIGHT = 580

STATS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pomodoro_stats.json")

MODE_WORK = "work"
MODE_SHORT_BREAK = "short_break"
MODE_LONG_BREAK = "long_break"

MODES = {
    MODE_WORK:     {"label": "专注",   "minutes": WORK_MINUTES,          "color": TOMATO_RED, "color_dark": TOMATO_DARK, "icon": "🎯"},
    MODE_SHORT_BREAK: {"label": "短休息", "minutes": SHORT_BREAK_MINUTES,   "color": GREEN,     "color_dark": GREEN_DARK,  "icon": "☕"},
    MODE_LONG_BREAK:  {"label": "长休息", "minutes": LONG_BREAK_MINUTES,    "color": BLUE,      "color_dark": BLUE_DARK,   "icon": "🌿"},
}


# ==================== 统计管理 ====================
class StatsManager:
    """管理每日专注统计数据的持久化"""

    def __init__(self, filepath=STATS_FILE):
        self.filepath = filepath
        self.data = self._load()

    def _load(self):
        """从 JSON 文件加载统计数据"""
        try:
            if os.path.exists(self.filepath):
                with open(self.filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
        return {}

    def _save(self):
        """保存统计数据到 JSON 文件"""
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except IOError:
            pass

    def get_today(self):
        """获取今天的统计数据"""
        today_str = str(date.today())
        if today_str not in self.data:
            self.data[today_str] = {"completed": 0, "focus_seconds": 0}
            self._save()
        return self.data[today_str]

    def add_completed_cycle(self, focus_seconds):
        """记录一个完成的专注周期"""
        today = self.get_today()
        today["completed"] += 1
        today["focus_seconds"] += focus_seconds
        self._save()

    def get_today_completed(self):
        """获取今日完成专注次数"""
        return self.get_today().get("completed", 0)

    def get_today_focus_seconds(self):
        """获取今日总专注秒数"""
        return self.get_today().get("focus_seconds", 0)

    def get_today_focus_minutes(self):
        """获取今日总专注分钟数"""
        return round(self.get_today_focus_seconds() / 60)


# ==================== 通知弹窗 ====================
class NotificationDialog:
    """番茄钟完成时的弹窗提醒"""

    def __init__(self, parent, title, message, mode_color, mode_icon,
                 on_start_next=None, on_dismiss=None):
        self.dialog = ctk.CTkToplevel(parent)
        self.dialog.title("")
        self.dialog.geometry("360x220")
        self.dialog.resizable(False, False)
        self.dialog.attributes("-topmost", True)
        self.dialog.transient(parent)
        self.dialog.protocol("WM_DELETE_WINDOW", self._on_dismiss if on_dismiss is None else on_dismiss)

        # 居中
        x = parent.winfo_x() + (parent.winfo_width() - 360) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 220) // 2
        self.dialog.geometry(f"+{x}+{y}")

        self.dialog.configure(fg_color=GRAY_DARK)

        # 图标和标题
        header = ctk.CTkLabel(
            self.dialog, text=f"{mode_icon} {title}",
            font=("Segoe UI", 22, "bold"), text_color=mode_color
        )
        header.pack(pady=(25, 10))

        # 消息
        msg = ctk.CTkLabel(
            self.dialog, text=message,
            font=("Segoe UI", 14), text_color=GRAY_TEXT
        )
        msg.pack(pady=(0, 20))

        # 按钮
        btn_frame = ctk.CTkFrame(self.dialog, fg_color="transparent")
        btn_frame.pack(pady=(0, 15))

        if on_start_next:
            start_btn = ctk.CTkButton(
                btn_frame, text="开始下一项 ▶",
                font=("Segoe UI", 13, "bold"),
                fg_color=mode_color, hover_color=TOMATO_DARK,
                text_color=WHITE, width=130, height=36,
                corner_radius=18, command=on_start_next
            )
            start_btn.pack(side="left", padx=(0, 10))

        dismiss_btn = ctk.CTkButton(
            btn_frame, text="关闭",
            font=("Segoe UI", 13),
            fg_color=GRAY_LIGHT, hover_color=GRAY_TEXT,
            text_color=WHITE, width=90, height=36,
            corner_radius=18, command=self._on_dismiss if on_dismiss is None else on_dismiss
        )
        dismiss_btn.pack(side="left", padx=(10, 0))

    def _on_dismiss(self):
        self.dialog.destroy()


# ==================== 圆形进度条 ====================
class CircularProgress(tk.Canvas):
    """绘制圆形进度条的画布组件"""

    def __init__(self, master, size=260, **kwargs):
        super().__init__(
            master, width=size, height=size,
            highlightthickness=0, bg=GRAY_DARK, **kwargs
        )
        self.size = size
        self.center = size // 2
        self.radius = size // 2 - 25
        self.width = 10
        self.current_color = TOMATO_RED

        # 背景圆环
        self.create_arc(
            self.center - self.radius, self.center - self.radius,
            self.center + self.radius, self.center + self.radius,
            start=90, extent=360, style="arc",
            outline=GRAY_LIGHT, width=self.width
        )

        # 进度圆环（从12点钟方向顺时针填充）
        self.progress_arc = self.create_arc(
            self.center - self.radius, self.center - self.radius,
            self.center + self.radius, self.center + self.radius,
            start=-90, extent=0, style="arc",
            outline=self.current_color, width=self.width
        )

        # 时间文字
        self.time_text = self.create_text(
            self.center, self.center - 12,
            text="25:00", font=("Segoe UI", 52, "bold"),
            fill=WHITE, anchor="center"
        )

        # 状态文字
        self.status_text = self.create_text(
            self.center, self.center + 40,
            text="准备就绪", font=("Segoe UI", 14),
            fill=GRAY_TEXT, anchor="center"
        )

    def set_color(self, color):
        """设置进度条颜色"""
        self.current_color = color
        self.itemconfig(self.progress_arc, outline=color)

    def set_progress(self, percent):
        """设置进度百分比 0~100"""
        percent = max(0, min(100, percent))
        # 顺时针填充：从-90度开始，负的extent = 顺时针
        extent = -360 * (percent / 100)
        self.itemconfig(self.progress_arc, extent=extent)

    def set_time(self, time_str):
        """设置时间显示文字"""
        self.itemconfig(self.time_text, text=time_str)

    def set_status(self, status):
        """设置状态文字"""
        self.itemconfig(self.status_text, text=status)


# ==================== 主应用 ====================
class PomodoroApp:
    """番茄钟桌面应用主类"""

    def __init__(self):
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("dark-blue")

        self.stats = StatsManager()
        self._init_variables()
        self._init_window()
        self._init_ui()
        self._update_stats_display()
        self._update_mode_colors()

    def _init_variables(self):
        """初始化所有状态变量"""
        self.current_mode = MODE_WORK
        self.running = False
        self.paused = False
        self.completed = False
        self.completed_work_cycles = self.stats.get_today_completed()
        self.end_time = 0
        self.total_seconds = WORK_MINUTES * 60
        self.remaining_seconds = self.total_seconds
        self.timer_job = None
        self.notification = None

    def _init_window(self):
        """创建主窗口"""
        self.window = ctk.CTk()
        self.window.title("🍅 番茄钟")
        self.window.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.window.resizable(False, False)
        self.window.configure(fg_color=GRAY_DARK)
        self.window.protocol("WM_DELETE_WINDOW", self._on_closing)

        # 居中屏幕
        screen_w = self.window.winfo_screenwidth()
        screen_h = self.window.winfo_screenheight()
        x = (screen_w - WINDOW_WIDTH) // 2
        y = (screen_h - WINDOW_HEIGHT) // 2
        self.window.geometry(f"+{x}+{y}")

    def _init_ui(self):
        """构建用户界面"""
        self._create_title()
        self._create_mode_buttons()
        self._create_timer_display()
        self._create_control_buttons()
        self._create_cycle_indicator()
        self._create_stats_display()

    # ---------- UI 组件 ----------

    def _create_title(self):
        """创建标题"""
        title_frame = ctk.CTkFrame(self.window, fg_color="transparent", height=50)
        title_frame.pack(pady=(20, 0))

        title = ctk.CTkLabel(
            title_frame, text="🍅 番茄钟",
            font=("Segoe UI", 26, "bold"), text_color=TOMATO_RED
        )
        title.pack()

        subtitle = ctk.CTkLabel(
            title_frame, text="专注高效，劳逸结合",
            font=("Segoe UI", 11), text_color=GRAY_TEXT
        )
        subtitle.pack(pady=(2, 0))

    def _create_mode_buttons(self):
        """创建模式切换按钮"""
        self.mode_frame = ctk.CTkFrame(self.window, fg_color="transparent")
        self.mode_frame.pack(pady=(15, 5))

        self.mode_btns = {}
        for i, (mode_id, config) in enumerate(MODES.items()):
            btn = ctk.CTkButton(
                self.mode_frame,
                text=f"{config['icon']} {config['label']}",
                font=("Segoe UI", 12, "bold"),
                width=110, height=34,
                corner_radius=17,
                fg_color=GRAY_LIGHT,
                hover_color=GRAY_TEXT,
                text_color=WHITE,
                command=lambda m=mode_id: self._switch_mode(m)
            )
            btn.grid(row=0, column=i, padx=5)
            self.mode_btns[mode_id] = btn

    def _create_timer_display(self):
        """创建计时器显示区域（圆形进度条）"""
        canvas_frame = ctk.CTkFrame(self.window, fg_color="transparent")
        canvas_frame.pack(pady=(10, 5))

        self.canvas = CircularProgress(canvas_frame, size=260)
        self.canvas.pack()
        self._update_time_display()

    def _create_control_buttons(self):
        """创建控制按钮（开始/暂停、重置）"""
        ctrl_frame = ctk.CTkFrame(self.window, fg_color="transparent")
        ctrl_frame.pack(pady=(12, 5))

        # 主按钮（开始/暂停）
        self.main_btn = ctk.CTkButton(
            ctrl_frame, text="▶  开始",
            font=("Segoe UI", 15, "bold"),
            width=140, height=42, corner_radius=21,
            fg_color=TOMATO_RED, hover_color=TOMATO_DARK,
            text_color=WHITE, command=self._toggle_timer
        )
        self.main_btn.grid(row=0, column=0, padx=(0, 10))

        # 重置按钮
        self.reset_btn = ctk.CTkButton(
            ctrl_frame, text="⟳  重置",
            font=("Segoe UI", 15, "bold"),
            width=110, height=42, corner_radius=21,
            fg_color=GRAY_LIGHT, hover_color=GRAY_TEXT,
            text_color=WHITE, command=self._reset_timer
        )
        self.reset_btn.grid(row=0, column=1, padx=(10, 0))

    def _create_cycle_indicator(self):
        """创建周期指示器（显示已完成番茄钟数/4）"""
        self.cycle_frame = ctk.CTkFrame(self.window, fg_color="transparent")
        self.cycle_frame.pack(pady=(10, 5))

        # 周期圆点
        self.dot_frame = ctk.CTkFrame(self.cycle_frame, fg_color="transparent")
        self.dot_frame.pack()

        self.dots = []
        for i in range(LONG_BREAK_CYCLES):
            dot = ctk.CTkLabel(
                self.dot_frame, text="●",
                font=("Segoe UI", 16), text_color=GRAY_LIGHT
            )
            dot.grid(row=0, column=i, padx=4)
            self.dots.append(dot)

        # 周期文字
        self.cycle_label = ctk.CTkLabel(
            self.cycle_frame,
            text=f"已完成 0/{LONG_BREAK_CYCLES} 个番茄钟",
            font=("Segoe UI", 12), text_color=GRAY_TEXT
        )
        self.cycle_label.pack(pady=(3, 0))

    def _create_stats_display(self):
        """创建统计信息显示"""
        self.stats_frame = ctk.CTkFrame(self.window, fg_color="transparent")
        self.stats_frame.pack(pady=(8, 0))

        stats_bg = ctk.CTkFrame(
            self.stats_frame, fg_color=GRAY_CARD,
            corner_radius=12, width=340, height=52
        )
        stats_bg.pack()
        stats_bg.pack_propagate(False)

        # 今日完成次数
        self.completed_label = ctk.CTkLabel(
            stats_bg, text="今日完成: 0 次",
            font=("Segoe UI", 12), text_color=GRAY_TEXT
        )
        self.completed_label.place(relx=0.25, rely=0.5, anchor="center")

        # 分隔线
        divider = ctk.CTkLabel(
            stats_bg, text="|",
            font=("Segoe UI", 14), text_color=GRAY_LIGHT
        )
        divider.place(relx=0.5, rely=0.5, anchor="center")

        # 总专注时长
        self.focus_label = ctk.CTkLabel(
            stats_bg, text="总时长: 0 分钟",
            font=("Segoe UI", 12), text_color=GRAY_TEXT
        )
        self.focus_label.place(relx=0.75, rely=0.5, anchor="center")

    # ---------- 核心逻辑 ----------

    def _switch_mode(self, mode):
        """切换工作/休息模式"""
        if self.running:
            return  # 运行中不允许切换

        self.current_mode = mode
        config = MODES[mode]
        self.total_seconds = config["minutes"] * 60
        self.remaining_seconds = self.total_seconds
        self.completed = False

        # 更新 UI
        self._update_time_display()
        self.canvas.set_progress(100)
        self.canvas.set_status("准备就绪")
        self._update_mode_colors()
        self._update_button_state()

    def _toggle_timer(self):
        """切换开始/暂停状态"""
        if self.completed:
            # 完成后点击开始 → 进入下一个模式
            self._start_next_mode()
            return

        if self.running:
            self._pause_timer()
        else:
            self._start_timer()

    def _start_timer(self):
        """开始计时"""
        if self.remaining_seconds <= 0:
            return

        self.running = True
        self.paused = False
        self.completed = False
        self.end_time = time.time() + self.remaining_seconds
        self.main_btn.configure(text="⏸  暂停", fg_color=YELLOW, hover_color="#FFC107")
        self.canvas.set_status("专注中...")
        self._timer_loop()

    def _pause_timer(self):
        """暂停计时"""
        self.running = False
        self.paused = True
        if self.timer_job:
            self.window.after_cancel(self.timer_job)
            self.timer_job = None
        self.main_btn.configure(text="▶  继续", fg_color=TOMATO_RED, hover_color=TOMATO_DARK)
        self.canvas.set_status("已暂停")

    def _reset_timer(self):
        """重置计时器"""
        self.running = False
        self.paused = False
        self.completed = False
        if self.timer_job:
            self.window.after_cancel(self.timer_job)
            self.timer_job = None

        config = MODES[self.current_mode]
        self.total_seconds = config["minutes"] * 60
        self.remaining_seconds = self.total_seconds

        self._update_time_display()
        self.canvas.set_progress(100)
        self.canvas.set_status("准备就绪")
        self._update_button_state()
        self._update_mode_colors()

    def _timer_loop(self):
        """计时器主循环（通过 after 每50ms调用一次）"""
        if not self.running:
            return

        now = time.time()
        self.remaining_seconds = max(0, self.end_time - now)

        self._update_time_display()

        # 更新进度
        progress = (self.remaining_seconds / self.total_seconds) * 100
        self.canvas.set_progress(progress)

        if self.remaining_seconds <= 0:
            self._on_timer_complete()
        else:
            self.timer_job = self.window.after(50, self._timer_loop)

    def _on_timer_complete(self):
        """计时完成处理"""
        self.running = False
        self.paused = False
        self.completed = True
        self.timer_job = None

        # 更新显示
        config = MODES[self.current_mode]
        self.canvas.set_time("00:00")
        self.canvas.set_progress(0)
        self.canvas.set_status("时间到！ 🎉")
        self.main_btn.configure(text="▶  继续", fg_color=TOMATO_RED, hover_color=TOMATO_DARK)

        # 播放提示音
        self._play_sound()

        # 如果是专注模式完成，记录统计
        if self.current_mode == MODE_WORK:
            # 实际专注的秒数（减去切换误差）
            actual_focus = self.total_seconds
            self.stats.add_completed_cycle(actual_focus)
            self.completed_work_cycles = self.stats.get_today_completed()
            self._update_stats_display()
            self._update_cycle_dots()

        # 显示通知弹窗
        self._show_completion_notification()

    def _start_next_mode(self):
        """启动下一个模式的计时"""
        if self.notification:
            try:
                self.notification.dialog.destroy()
            except Exception:
                pass
            self.notification = None

        # 判断下一个模式
        if self.current_mode == MODE_WORK:
            # 检查是否需要长休息
            total_completed = self.stats.get_today_completed()
            if total_completed > 0 and total_completed % LONG_BREAK_CYCLES == 0:
                next_mode = MODE_LONG_BREAK
            else:
                next_mode = MODE_SHORT_BREAK
        else:
            next_mode = MODE_WORK

        self.current_mode = next_mode
        config = MODES[next_mode]
        self.total_seconds = config["minutes"] * 60
        self.remaining_seconds = self.total_seconds
        self.completed = False

        self._update_time_display()
        self.canvas.set_progress(100)
        self.canvas.set_status("准备就绪")
        self._update_mode_colors()
        self._update_button_state()

        # 自动开始
        self._start_timer()

    # ---------- 通知和音效 ----------

    def _play_sound(self):
        """播放完成提示音（使用 winsound 内置蜂鸣）"""
        try:
            if self.current_mode == MODE_WORK:
                # 专注完成：欢快的上升音阶
                for freq in [523, 659, 784, 1047]:
                    winsound.Beep(freq, 150)
                    time.sleep(0.05)
            else:
                # 休息完成：柔和的双音
                for freq in [440, 523]:
                    winsound.Beep(freq, 200)
                    time.sleep(0.1)
        except Exception:
            pass  # 音效播放失败不影响功能

    def _show_completion_notification(self):
        """显示完成通知弹窗"""
        config = MODES[self.current_mode]

        if self.current_mode == MODE_WORK:
            title = "专注完成！"
            message = f"太棒了！已完成 {self.stats.get_today_completed()} 个番茄钟"
            next_title = "开始休息 ▶"
            icon = "🎯"
        else:
            title = "休息结束！"
            message = "休息时间到，准备好继续工作了吗？"
            next_title = "开始专注 ▶"
            icon = config["icon"]

        self.notification = NotificationDialog(
            parent=self.window,
            title=title,
            message=message,
            mode_color=config["color"],
            mode_icon=icon,
            on_start_next=self._start_next_mode,
            on_dismiss=self._dismiss_notification
        )

    def _dismiss_notification(self):
        """关闭通知弹窗"""
        if self.notification:
            try:
                self.notification.dialog.destroy()
            except Exception:
                pass
            self.notification = None

    # ---------- UI 更新辅助方法 ----------

    def _update_time_display(self):
        """更新时间显示"""
        mins = int(self.remaining_seconds // 60)
        secs = int(self.remaining_seconds % 60)
        self.canvas.set_time(f"{mins:02d}:{secs:02d}")

    def _update_mode_colors(self):
        """根据当前模式更新界面配色"""
        config = MODES[self.current_mode]
        color = config["color"]

        # 更新主按钮颜色
        if not self.running and not self.paused:
            self.main_btn.configure(fg_color=color, hover_color=config["color_dark"])

        # 更新进度条颜色
        self.canvas.set_color(color)

        # 更新模式按钮状态
        for mode_id, btn in self.mode_btns.items():
            if mode_id == self.current_mode:
                btn.configure(
                    fg_color=MODES[mode_id]["color"],
                    hover_color=MODES[mode_id]["color_dark"]
                )
            else:
                btn.configure(fg_color=GRAY_LIGHT, hover_color=GRAY_TEXT)

    def _update_button_state(self):
        """更新按钮状态文字"""
        if self.completed:
            self.main_btn.configure(text="▶  继续", fg_color=TOMATO_RED)
        elif self.running:
            self.main_btn.configure(text="⏸  暂停", fg_color=YELLOW, hover_color="#FFC107")
        elif self.paused:
            self.main_btn.configure(text="▶  继续", fg_color=TOMATO_RED)
        else:
            self.main_btn.configure(text="▶  开始", fg_color=MODES[self.current_mode]["color"])

    def _update_stats_display(self):
        """更新统计信息显示"""
        completed = self.stats.get_today_completed()
        focus_min = self.stats.get_today_focus_minutes()
        self.completed_label.configure(text=f"今日完成: {completed} 次")
        self.focus_label.configure(text=f"总时长: {focus_min} 分钟")

    def _update_cycle_dots(self):
        """更新周期指示圆点"""
        completed = self.stats.get_today_completed()
        current_cycle = completed % LONG_BREAK_CYCLES
        if current_cycle == 0 and completed > 0:
            current_cycle = LONG_BREAK_CYCLES

        # 更新后自动推送到下次长休息的正确计数
        for i in range(LONG_BREAK_CYCLES):
            if i < current_cycle:
                self.dots[i].configure(text_color=TOMATO_RED)
            else:
                self.dots[i].configure(text_color=GRAY_LIGHT)

        self.cycle_label.configure(
            text=f"已完成 {completed} 个番茄钟"
        )

    def _on_closing(self):
        """窗口关闭处理"""
        if self.running:
            self._pause_timer()
        self.window.destroy()

    def run(self):
        """启动应用主循环"""
        self.window.mainloop()


# ==================== 主入口 ====================
if __name__ == "__main__":
    app = PomodoroApp()
    app.run()
