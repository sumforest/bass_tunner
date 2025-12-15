#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
部署脚本：将项目推送到GitHub仓库
"""

import os
import subprocess

def run_command(command):
    """运行shell命令并打印输出"""
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, cwd=os.getcwd())
        print(f"执行命令: {command}")
        if result.stdout:
            print(f"输出: {result.stdout}")
        if result.stderr:
            print(f"错误: {result.stderr}")
        return result.returncode == 0
    except Exception as e:
        print(f"执行命令时出错: {e}")
        return False

def deploy_to_github():
    """部署项目到GitHub"""
    print("开始部署项目到GitHub...")
    
    # 初始化git仓库
    print("\n1. 初始化git仓库...")
    if not run_command("git init"):
        print("初始化git仓库失败")
        return False
    
    # 配置git用户信息（如果需要）
    print("\n2. 配置git用户信息...")
    run_command("git config user.name \"GitHub Deployment\"")
    run_command("git config user.email \"deployment@example.com\"")
    
    # 添加所有文件
    print("\n3. 添加所有文件...")
    if not run_command("git add ."):
        print("添加文件失败")
        return False
    
    # 创建提交
    print("\n4. 创建提交...")
    if not run_command("git commit -m \"Initial commit: Bass Tuner for NUX MP-2\""):
        print("创建提交失败")
        return False
    
    # 添加远程仓库
    print("\n5. 添加远程仓库...")
    run_command("git remote remove origin")  # 先移除可能存在的origin
    if not run_command("git remote add origin https://github.com/sumforest/bass_tunner.git"):
        print("添加远程仓库失败")
        return False
    
    # 推送到GitHub
    print("\n6. 推送到GitHub...")
    run_command("git branch -M main")
    if not run_command("git push -u origin main"):
        print("推送失败，请确保您有权限访问该仓库")
        return False
    
    print("\n部署成功完成！")
    return True

if __name__ == "__main__":
    # 切换到项目目录
    project_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_dir)
    
    deploy_to_github()