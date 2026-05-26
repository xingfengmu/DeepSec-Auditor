#Requires AutoHotkey v2.0
#MaxThreadsPerHotkey 5 

global RunID := 0
global IsWaiting := false

; 唤醒按键：按下 Alt + Shift + Q 触发
!+q::
{
    global RunID, IsWaiting

    ; ================= 核心防御修复 =================
    ; 强制等待你物理松开这三个按键，防止 AHK 底层伪装触发 M365 Copilot 冲突
    KeyWait("Alt")
    KeyWait("Shift")
    KeyWait("q")
    ; ================================================

    RunID++              
    CurrentID := RunID   
    IsWaiting := true    

    ; 彻底清空剪贴板 (包含以前的图片和文本)
    A_Clipboard := ""  
    
    ; 呼出 Windows 原生截图
    Send("#+s") 
    
    waiting_time := 0
    success := false
    
    ; 监听剪贴板 (参数 1 允许图片进入)
    While (waiting_time < 30 && IsWaiting)
    {
        if (CurrentID != RunID)
            return
            
        if (ClipWait(0.5, 1))
        {
            success := true
            break
        }
        waiting_time++
    }
    
    if (CurrentID != RunID)
        return
        
    IsWaiting := false 
    
    if (success)
    {
        Sleep(300) 
        Run('pythonw.exe "' A_ScriptDir '\..\src\ai_audit.py"')
    }
    else
    {
        ToolTip("原生截图取消或未框选")
        SetTimer () => ToolTip(), -1000
    }
}

~Esc::
{
    global IsWaiting, RunID
    if (IsWaiting)
    {
        IsWaiting := false 
        RunID++            
    }
}