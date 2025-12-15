@echo off
echo 正在部署项目到GitHub...

REM 初始化git仓库（如果尚未初始化）
git init

REM 添加所有文件
git add .

REM 创建初始提交
git commit -m "Initial commit: Bass Tuner for NUX MP-2"

REM 添加远程仓库
git remote add origin https://github.com/sumforest/bass_tunner.git

REM 推送到GitHub
git branch -M main
git push -u origin main

echo 部署完成！
pause