#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
贝斯调音器主程序入口
适用于NUX MP-2吉他效果器
"""

import tkinter as tk
from bass_tuner_nux import BassTunerApp

if __name__ == "__main__":
    root = tk.Tk()
    app = BassTunerApp(root)
    root.mainloop()