import sys
import os
import json
import requests
import tempfile
import tkinter as tk
from tkinter import scrolledtext
import threading

# ================= 新增：引入本地视觉 OCR 引擎 =================
from PIL import ImageGrab
from rapidocr_onnxruntime import RapidOCR
# ===============================================================

# ================= 解决 Windows 字体发虚 =================
try:
    from ctypes import windll
    windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

# ================= 配置区域 =================
DEEPSEEK_API_KEY = "你的真实_API_KEY"
API_URL = "https://api.deepseek.com/v1/chat/completions"
MODEL_NAME = "deepseek-reasoner" 
HISTORY_FILE = os.path.join(os.path.dirname(__file__), "deepsec_history.json")
MAX_HISTORY_TURNS = 3 
# ==========================================

def get_clipboard_text():
    """智能剪贴板读取：优先读取纯文本，若是图片则本地静默 OCR"""
    try:
        # 1. 先尝试直接获取纯文本 (兼容手动 Ctrl+C 复制的代码)
        root_tmp = tk.Tk()
        root_tmp.withdraw()
        try:
            text = root_tmp.clipboard_get()
            root_tmp.destroy()
            if text.strip(): return text
        except Exception:
            root_tmp.destroy()
            pass # 没拿到文本，说明可能是新截的图

        # 2. 如果剪贴板里没文本，尝试抓取刚才截的图片
        img = ImageGrab.grabclipboard()
        if img is None:
            return None

        # 3. 唤醒本地轻量级 RapidOCR 引擎进行秒级识别
        engine = RapidOCR()
        
        # 将剪贴板的内存图片暂存到系统的临时目录，防止路径污染
        temp_img_path = os.path.join(tempfile.gettempdir(), "deepsec_snip.png")
        img.save(temp_img_path, "PNG")

        # 执行本地离线 OCR
        result, _ = engine(temp_img_path)

        if result:
            # result 是一个列表，每个元素格式为: [边界框坐标, 识别出的文本, 置信度]
            # 我们直接把所有行拼接成一段完整的纯文本代码
            extracted_text = "\n".join([item[1] for item in result])
            return extracted_text
        else:
            return "【本地视觉模块提示】：未能从截图中识别出有效文字，请重试。"

    except Exception as e:
        return f"【本地视觉模块错误】: {str(e)}"
# ============================================================

# ================= 记忆管理 =================
def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_history(history):
    if len(history) > MAX_HISTORY_TURNS * 2:
        history = history[-(MAX_HISTORY_TURNS * 2):]
    with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

def clear_history():
    if os.path.exists(HISTORY_FILE):
        os.remove(HISTORY_FILE)

# ================= 流式网络请求 =================
def call_deepseek_r1_stream(code_text, chunk_callback, finish_callback):
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }
    
    system_prompt = (
        "你是一个深谙底层架构的二进制安全专家与全栈工程师。\n"
        "请分析用户提供的代码或报错，给出：1. 核心因果分析；2. 生产环境可用的完整修复代码。\n"
        "注意：请使用标准 Markdown 格式回复，代码块必须用 ``` 包裹。"
    )
    
    messages = [{"role": "system", "content": system_prompt}]
    history = load_history()
    messages.extend(history)
    messages.append({"role": "user", "content": code_text})
    
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": True 
    }
    
    try:
        response = requests.post(API_URL, headers=headers, json=payload, stream=True, timeout=60)
        response.raise_for_status()

        has_started_thinking = False
        has_finished_thinking = False
        full_reasoning, full_content = "", ""

        for line in response.iter_lines():
            if line:
                decoded_line = line.decode('utf-8')
                if decoded_line == "data: [DONE]": break
                if decoded_line.startswith("data: "):
                    data_str = decoded_line[6:]
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        
                        reasoning = delta.get("reasoning_content")
                        content = delta.get("content")
                        
                        if reasoning:
                            if not has_started_thinking:
                                chunk_callback("【AI 深度思维链】:\n", "thinking")
                                has_started_thinking = True
                            full_reasoning += reasoning
                            chunk_callback(reasoning, "thinking")
                            
                        if content:
                            if has_started_thinking and not has_finished_thinking:
                                chunk_callback("\n---\n", "thinking")
                                has_finished_thinking = True
                            full_content += content
                            chunk_callback(content, "normal")
                            
                    except json.JSONDecodeError:
                        continue
        
        history.append({"role": "user", "content": code_text})
        history.append({"role": "assistant", "content": full_content})
        save_history(history)
        
        final_full_text = ""
        if full_reasoning:
            final_full_text += f"【AI 深度思维链】:\n{full_reasoning}\n---\n"
        final_full_text += full_content
        finish_callback(final_full_text)

    except Exception as e:
        chunk_callback(f"\n[请求异常]: {str(e)}", "normal")
        finish_callback(None)

# ================= GUI 前端实现 =================
def create_window(code_text):
    root = tk.Tk()
    root.title(f"DeepSec AI 审计助手 - [当前引擎: {MODEL_NAME}]")
    root.geometry("850x750")  # 稍微加高一点以容纳输入框
    root.attributes("-topmost", True)
    root.configure(bg="#1E1E1E") 
    
    root.bind("<Escape>", lambda event: root.destroy())
    
    # --- 1. 聊天记录显示区 ---
    txt_area = scrolledtext.ScrolledText(
        root, wrap=tk.WORD, bg="#1E1E1E", fg="#D4D4D4", 
        insertbackground="white", borderwidth=0, highlightthickness=0,
        selectbackground="#264F78", selectforeground="#ffffff" 
    )
    txt_area.pack(fill=tk.BOTH, expand=True, padx=20, pady=(20, 10))

    # --- 2. 底部无缝追问输入区 (VS Code 终端风格) ---
    input_frame = tk.Frame(root, bg="#1E1E1E")
    input_frame.pack(fill=tk.X, side=tk.BOTTOM, padx=20, pady=(0, 20))

    ask_entry = tk.Entry(
        input_frame, bg="#2D2D2D", fg="#858585", font=("Microsoft YaHei", 11),
        insertbackground="white", borderwidth=0, 
        highlightthickness=1, highlightbackground="#3C3C3C", highlightcolor="#007ACC"
    )
    ask_entry.pack(fill=tk.X, ipady=8, ipadx=10)
    ask_entry.insert(0, "输入追问内容，按 Enter 发送...")

    # 输入框焦点与占位符管理
    def on_entry_click(event):
        if ask_entry.get() == "输入追问内容，按 Enter 发送...":
            ask_entry.delete(0, "end")
            ask_entry.config(fg="#D4D4D4")
            
    def on_entry_focusout(event):
        if ask_entry.get().strip() == "":
            ask_entry.insert(0, "输入追问内容，按 Enter 发送...")
            ask_entry.config(fg="#858585")

    ask_entry.bind('<FocusIn>', on_entry_click)
    ask_entry.bind('<FocusOut>', on_entry_focusout)

    # --- 复制与菜单功能 ---
    def copy_text(event=None):
        try:
            selected_text = txt_area.selection_get()
            root.clipboard_clear()
            root.clipboard_append(selected_text)
            root.update()
        except tk.TclError:
            pass 
        return "break" 

    def action_clear_memory():
        clear_history()
        txt_area.config(state=tk.NORMAL)
        txt_area.insert(tk.END, "\n\n[系统提示]：本地上下文记忆已清除，您可以开启全新会话。\n\n", "thinking")
        txt_area.see(tk.END)
        txt_area.config(state=tk.DISABLED)

    txt_area.bind("<Control-c>", copy_text)
    txt_area.bind("<Control-C>", copy_text)

    context_menu = tk.Menu(root, tearoff=0, bg="#2D2D2D", fg="#D4D4D4", 
                           activebackground="#094771", activeforeground="#ffffff", font=("Microsoft YaHei", 10))
    context_menu.add_command(label="📋 复制选中内容 (Ctrl+C)", command=copy_text)
    context_menu.add_separator()
    context_menu.add_command(label="🧠 清除记忆 (开始新会话)", command=action_clear_memory)
    txt_area.bind("<Button-3>", lambda e: context_menu.tk_popup(e.x_root, e.y_root))

    def prevent_edit(event):
        nav_keys = ('Up', 'Down', 'Left', 'Right', 'Prior', 'Next', 'Home', 'End', 'Control_L', 'Control_R', 'Shift_L', 'Shift_R', 'Escape')
        if event.keysym in nav_keys: return None
        if (event.state & 4) and event.keysym.lower() in ('c', 'a'): return None
        return "break"
    txt_area.bind("<Key>", prevent_edit)
    
    # --- UI 标签样式定义 ---
    txt_area.tag_configure("normal", font=("Microsoft YaHei", 11), foreground="#D4D4D4")
    txt_area.tag_configure("thinking", font=("Microsoft YaHei", 10, "italic"), foreground="#6A9955")
    txt_area.tag_configure("header", font=("Microsoft YaHei", 14, "bold"), foreground="#569CD6")
    txt_area.tag_configure("user_msg", font=("Microsoft YaHei", 12, "bold"), foreground="#E5E510") # 追问气泡黄色
    txt_area.tag_configure("code_block", font=("Consolas", 11), foreground="#CE9178", background="#2D2D2D", 
                           selectbackground="#264F78", selectforeground="#ffffff")
    txt_area.tag_configure("inline_code", font=("Consolas", 11), foreground="#DCDCAA", background="#2D2D2D", 
                           selectbackground="#264F78", selectforeground="#ffffff")

    # ================= 核心机制：对话流引擎 =================
    current_stream_start = "1.0" # 用于记录最新一条 AI 回复在文本框里的起始位置

    def ui_append_chunk(text, tag):
        def _append():
            txt_area.config(state=tk.NORMAL)
            txt_area.insert(tk.END, text, tag)
            txt_area.see(tk.END)
            txt_area.config(state=tk.DISABLED)
        root.after(0, _append)

    def ui_render_markdown(full_text):
        if not full_text: 
            root.after(0, lambda: ask_entry.config(state=tk.NORMAL))
            return
            
        def _render():
            txt_area.config(state=tk.NORMAL)
            # 仅删除当前轮次的流式草稿，绝不误删之前的聊天记录！
            txt_area.delete(current_stream_start, tk.END)
            
            lines = full_text.split('\n')
            in_code_block, in_thinking = False, False
            
            for line in lines:
                if line.strip().startswith("```"):
                    in_code_block = not in_code_block
                    txt_area.insert(tk.END, "\n", "normal") 
                    continue
                if "【AI 深度思维链】" in line:
                    in_thinking = True
                    txt_area.insert(tk.END, line + "\n", "thinking")
                    continue
                if in_thinking and line.strip() == "---":
                    in_thinking = False
                    txt_area.insert(tk.END, line + "\n", "thinking")
                    continue
                
                if in_code_block:
                    txt_area.insert(tk.END, line + "\n", "code_block")
                elif in_thinking:
                    txt_area.insert(tk.END, line + "\n", "thinking")
                elif line.strip().startswith("#"):
                    clean_title = line.lstrip("#").strip()
                    txt_area.insert(tk.END, clean_title + "\n", "header")
                else:
                    parts = line.split("`")
                    for i, part in enumerate(parts):
                        if i % 2 == 1: txt_area.insert(tk.END, part, "inline_code")
                        else: txt_area.insert(tk.END, part, "normal")
                    txt_area.insert(tk.END, "\n", "normal")
            
            txt_area.see(tk.END)
            txt_area.config(state=tk.DISABLED)
            
            # AI 回答完毕，解锁输入框并恢复焦点
            ask_entry.config(state=tk.NORMAL)
            ask_entry.focus()
            
        root.after(0, _render)

    # ================= 调度核心：发送提问 =================
    def start_stream(prompt_text, is_first=False):
        nonlocal current_stream_start
        txt_area.config(state=tk.NORMAL)
        
        if not is_first:
            # 如果是追问，在界面上打出用户的问题
            txt_area.insert(tk.END, f"\n\n", "normal")
            txt_area.insert(tk.END, f"👤 追问: {prompt_text}\n\n", "user_msg")
            
        txt_area.insert(tk.END, f"🚀 正在唤醒 【{MODEL_NAME}】 深度推演...\n\n", "thinking")
        
        # 精确记录 AI 回复的起始索引点
        current_stream_start = txt_area.index("end-1c")
        txt_area.see(tk.END)
        txt_area.config(state=tk.DISABLED)
        
        # 锁定输入框，防止疯狂按回车
        ask_entry.config(state=tk.DISABLED)
        
        threading.Thread(
            target=call_deepseek_r1_stream, 
            args=(prompt_text, ui_append_chunk, ui_render_markdown), 
            daemon=True
        ).start()

    # 绑定回车键事件
    def handle_return_key(event):
        question = ask_entry.get().strip()
        if question and question != "输入追问内容，按 Enter 发送...":
            ask_entry.delete(0, tk.END)
            start_stream(question)

    ask_entry.bind('<Return>', handle_return_key)

    # --- 启动初始的截图问答 ---
    start_stream(code_text, is_first=True)
    
    root.mainloop()

if __name__ == "__main__":
    captured_code = get_clipboard_text()
    if captured_code:
        create_window(captured_code)