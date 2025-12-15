import tkinter as tk
from tkinter import ttk, messagebox
import numpy as np
import sounddevice as sd
import librosa
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import matplotlib.patches as patches

# 贝斯标准四弦调音 (E1, A1, D2, G2)
BASS_STRINGS = {
    'E1': 41.20,
    'A1': 55.00,
    'D2': 73.42,
    'G2': 98.00
}

# 音名映射（去掉八度数字）
NOTE_NAMES = {
    'E1': 'E',
    'A1': 'A',
    'D2': 'D',
    'G2': 'G'
}

# 每根弦的专用参数
STRING_PARAMETERS = {
    'E1': {'fmin': 30.0, 'fmax': 60.0, 'threshold': 0.003},   # E弦最低音，需要最高灵敏度
    'A1': {'fmin': 45.0, 'fmax': 80.0, 'threshold': 0.004},   # A弦
    'D2': {'fmin': 60.0, 'fmax': 110.0, 'threshold': 0.005},  # D弦
    'G2': {'fmin': 80.0, 'fmax': 150.0, 'threshold': 0.006}   # G弦最高音，灵敏度相对较低
}

# 添加平滑滤波参数
SMOOTHING_FACTOR = 0.15  # 进一步降低平滑因子使响应更平缓

def freq_to_cents(measured, target):
    if measured <= 0 or target <= 0:
        return 0.0
    return 1200 * np.log2(measured / target)

class BassTunerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("贝斯调音器 - 适配 NUX MP-2")
        self.root.geometry("560x520")
        self.root.resizable(False, False)
        self.root.configure(bg='#f0f0f0')

        self.is_listening = False
        self.stream = None
        self.selected_device_id = None
        self.device_names = []
        self.device_ids = []

        # 平滑滤波变量
        self.last_cents = 0.0
        self.smoothed_cents = 0.0
        
        # 音高稳定性检测变量
        self.pitch_history = []  # 存储最近几次的音高检测结果
        self.confidence_history = []  # 存储置信度历史
        self.history_size = 10  # 增加历史记录大小以获得更好的平滑效果

        self.create_widgets()
        # 不再在初始化时填充设备列表

    def create_widgets(self):
        # 标题
        title = tk.Label(self.root, text="🎸 4弦贝斯调音器", font=("Arial", 16, "bold"), bg='#f0f0f0')
        title.pack(pady=8)

        # 设备选择
        tk.Label(self.root, text="选择音频输入设备:", bg='#f0f0f0').pack()
        self.device_combo = ttk.Combobox(self.root, state="readonly", width=55)
        self.device_combo.pack(pady=5)

        # 控制按钮
        self.btn_toggle = ttk.Button(self.root, text="开始调音", command=self.toggle_listen)
        self.btn_toggle.pack(pady=8)

        # 调音仪表盘（Matplotlib）
        self.fig = Figure(figsize=(5, 2.8), dpi=100, facecolor='#f0f0f0')
        self.ax = self.fig.add_subplot(111, facecolor='#f0f0f0')
        self.setup_gauge()
        self.canvas = FigureCanvasTkAgg(self.fig, self.root)
        self.canvas.get_tk_widget().pack(pady=5)

        # 信息显示
        self.info_label = tk.Label(self.root, text="未检测到信号", font=("Consolas", 10), bg='#f0f0f0', fg='gray')
        self.info_label.pack(pady=5)

        # 提示
        hint = "提示：\n1. 贝斯接入 NUX MP-2 的 GUITAR IN\n2. USB 连接电脑\n3. 选择 'NUX Mighty Plug' 作为输入设备"
        tk.Label(self.root, text=hint, bg='#f0f0f0', fg='gray', justify='left').pack(pady=5)

    def setup_gauge(self):
        self.ax.clear()
        self.ax.set_xlim(-60, 60)
        self.ax.set_ylim(-1, 1)
        self.ax.axis('off')

        # 绿色准确区（±5 音分）
        green_zone = patches.Rectangle((-5, -0.2), 10, 0.4, color='green', alpha=0.3)
        self.ax.add_patch(green_zone)

        # 刻度线
        for cent in range(-50, 51, 10):
            y = -0.35 if cent % 20 == 0 else -0.25
            self.ax.plot([cent, cent], [-0.1, y], 'black', lw=1)
            if cent % 20 == 0:
                self.ax.text(cent, y - 0.12, str(cent), ha='center', va='top', fontsize=9)

        # 中心线
        self.ax.axvline(0, color='gray', linestyle='--', linewidth=1)

        # 指针和音名
        self.needle, = self.ax.plot([0, 0], [0, 0.6], 'red', lw=3, visible=False)
        self.note_text = self.ax.text(0, 0.7, "—", ha='center', fontsize=14, weight='bold', color='black')

        self.fig.tight_layout()

    def get_nux_input_devices(self):
        """获取所有可用的 NUX MP-2 音频输入设备"""
        try:
            devices = sd.query_devices()
            nux_inputs = []
            for i, dev in enumerate(devices):
                # 只添加包含 NUX 或 Mighty 字样的输入设备
                if dev['max_input_channels'] > 0 and ('NUX' in dev['name'] or 'Mighty' in dev['name'] or 'USB Audio' in dev['name']):
                    nux_inputs.append((i, dev['name']))
            return nux_inputs
        except Exception as e:
            messagebox.showerror("错误", f"无法获取音频设备列表:\n{str(e)}")
            return []

    def populate_device_list(self):
        devices = self.get_nux_input_devices()
        if not devices:
            messagebox.showerror("错误", "未检测到 NUX MP-2 音频输入设备！\n请检查 NUX MP-2 是否已正确连接。")
            return False

        self.device_names = [name for _, name in devices]
        self.device_ids = [idx for idx, _ in devices]
        self.device_combo['values'] = self.device_names

        # 默认选择第一个设备
        self.device_combo.current(0)
        return True

    def toggle_listen(self):
        if not self.is_listening:
            # 只在开始监听时获取设备列表
            if not self.populate_device_list():
                return
            self.start_listening()
        else:
            self.stop_listening()

    def start_listening(self):
        try:
            idx = self.device_combo.current()
            if idx == -1:
                messagebox.showwarning("警告", "请选择一个输入设备")
                return
            self.selected_device_id = self.device_ids[idx]

            self.is_listening = True
            self.btn_toggle.config(text="停止调音")
            self.info_label.config(text="正在监听...", fg='green')

            self.stream = sd.InputStream(
                device=self.selected_device_id,
                channels=1,
                samplerate=44100,  # 保持采样率
                callback=self.audio_callback,
                blocksize=8192,    # 增加块大小以更好地捕获低频
                latency='low',
                dtype=np.float32   # 明确指定数据类型以避免溢出
            )
            self.stream.start()
        except Exception as e:
            messagebox.showerror("错误", f"无法启动音频流:\n{str(e)}")
            self.is_listening = False

    def stop_listening(self):
        self.is_listening = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        self.btn_toggle.config(text="开始调音")
        self.info_label.config(text="已停止", fg='gray')
        self.update_display(0, "—", "")
        
        # 清空历史记录
        self.pitch_history.clear()
        self.confidence_history.clear()
        self.last_cents = 0.0
        self.smoothed_cents = 0.0

    def moving_average_filter(self, data, window_size=5):
        """移动平均滤波器"""
        if len(data) < window_size:
            return np.mean(data) if data else 0
        return np.mean(data[-window_size:])

    def exponential_smoothing(self, current_value, last_smoothed, alpha=0.15):
        """指数平滑算法"""
        return alpha * current_value + (1 - alpha) * last_smoothed

    def audio_callback(self, indata, frames, time, status):
        if status:
            print(status)
        # 处理输入溢出
        if status.input_overflow:
            print("警告: 输入缓冲区溢出")
            return
            
        signal = indata[:, 0].copy()
        
        # 防止输入信号溢出
        signal = np.clip(signal, -1.0, 1.0)
        
        # 使用 YIN 算法（适合低频）- 动态调整参数
        try:
            # 先进行一次宽范围的检测，确定大致频率范围
            coarse_f0 = librosa.yin(
                signal, 
                fmin=30.0, 
                fmax=200.0, 
                sr=44100,
                frame_length=8192,
                trough_threshold=0.1
            )
            
            # 如果检测到频率，确定最接近的弦并使用该弦的专用参数
            if coarse_f0 is not None and len(coarse_f0) > 0 and np.max(coarse_f0) > 30:
                # 获取有效的频率值
                valid_coarse = coarse_f0[coarse_f0 > 30]
                if len(valid_coarse) > 0:
                    avg_freq = np.median(valid_coarse)
                    
                    # 找到最接近的弦
                    closest_string = min(BASS_STRINGS.items(), key=lambda item: abs(item[1] - avg_freq))
                    string_name, target_freq = closest_string
                    
                    # 获取该弦的专用参数
                    params = STRING_PARAMETERS[string_name]
                    
                    # 检查信号幅度是否超过该弦的阈值
                    signal_amplitude = np.max(np.abs(signal))
                    if signal_amplitude < params['threshold']:
                        # 信号太弱，视为静音
                        self.root.after(0, self.update_display, 0, "—", "")
                        # 清空历史记录
                        self.pitch_history.clear()
                        self.confidence_history.clear()
                        return
                    
                    # 使用该弦的专用参数进行精确检测
                    fine_f0 = librosa.yin(
                        signal,
                        fmin=params['fmin'],
                        fmax=params['fmax'],
                        sr=44100,
                        frame_length=8192,
                        trough_threshold=0.15
                    )
                    
                    # 处理精细检测结果
                    if fine_f0 is not None and len(fine_f0) > 0:
                        valid_fine = fine_f0[fine_f0 > 30]
                        if len(valid_fine) > 0:
                            pitch = float(np.median(valid_fine))
                            
                            # 音高稳定性检测
                            if pitch > 30:
                                self.pitch_history.append(pitch)
                                
                                # 保持历史记录大小
                                if len(self.pitch_history) > self.history_size:
                                    self.pitch_history.pop(0)
                                
                                # 计算置信度（基于历史记录的一致性）
                                if len(self.pitch_history) > 1:
                                    std_dev = np.std(self.pitch_history)
                                    # 标准差越小，置信度越高
                                    confidence = max(0, 1 - std_dev/50)  
                                else:
                                    confidence = 1.0
                                    
                                self.confidence_history.append(confidence)
                                if len(self.confidence_history) > self.history_size:
                                    self.confidence_history.pop(0)
                                
                                # 使用加权移动平均，置信度高的权重更大
                                if len(self.pitch_history) >= 3:  # 至少需要3个样本
                                    weights = np.array(self.confidence_history)
                                    if np.sum(weights) > 0:
                                        weights = weights / np.sum(weights)  # 归一化权重
                                        weighted_avg_pitch = np.average(self.pitch_history, weights=weights)
                                    else:
                                        weighted_avg_pitch = np.median(self.pitch_history[-5:])  # 使用最近5个值的中位数
                                else:
                                    weighted_avg_pitch = pitch
                                
                                # 计算音分偏差
                                cents = freq_to_cents(weighted_avg_pitch, target_freq)
                                
                                # 多级平滑处理
                                # 1. 指数平滑
                                exp_smoothed = self.exponential_smoothing(cents, self.smoothed_cents, SMOOTHING_FACTOR)
                                # 2. 再次应用移动平均
                                self.smoothed_cents = self.moving_average_filter(
                                    [self.smoothed_cents, exp_smoothed, exp_smoothed], 3  # 重复exp_smoothed以增加平滑度
                                )
                                
                                # 使用音名而不是完整的音高名
                                display_note = NOTE_NAMES.get(string_name, string_name)
                                self.root.after(0, self.update_display, self.smoothed_cents, display_note, weighted_avg_pitch)
                            else:
                                self.root.after(0, self.update_display, 0, "—", "")
                                # 清空历史记录
                                self.pitch_history.clear()
                                self.confidence_history.clear()
                        else:
                            self.root.after(0, self.update_display, 0, "—", "")
                    else:
                        self.root.after(0, self.update_display, 0, "—", "")
                else:
                    self.root.after(0, self.update_display, 0, "—", "")
            else:
                # 没有检测到有效音高
                self.root.after(0, self.update_display, 0, "—", "")
                # 清空历史记录
                self.pitch_history.clear()
                self.confidence_history.clear()
                
        except Exception as e:
            print(f"音高检测出错: {e}")
            self.root.after(0, self.update_display, 0, "—", "")

    def update_display(self, cents, note, freq_str=""):
        # 更新指针
        self.needle.set_data([0, np.clip(cents, -55, 55)], [0, 0.6])
        self.needle.set_visible(True)
        self.note_text.set_text(note)

        # 构建信息文本
        if freq_str:
            freq_val = float(freq_str)
            info = f"频率: {freq_val:.2f} Hz | 目标: {note} ({BASS_STRINGS.get(note, freq_str):.2f} Hz)\n"
            info += f"偏差: {cents:+.1f} 音分"
            if abs(cents) <= 5:
                info += " → ✅ 准确"
                color = 'green'
            elif cents < -5:
                info += " → 📉 偏低"
                color = 'blue'
            else:
                info += " → 📈 偏高"
                color = 'red'
        else:
            info = "未检测到有效音高..."
            color = 'gray'

        self.info_label.config(text=info, fg=color)
        self.canvas.draw()


if __name__ == "__main__":
    root = tk.Tk()
    app = BassTunerApp(root)
    root.mainloop()