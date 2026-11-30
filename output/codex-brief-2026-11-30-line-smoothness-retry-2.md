再退回。解释器是好的，是沙箱把路径引号弄坏了。不要再停。

验收方在沙箱外已用下面这个解释器跑通依赖：

`E:\Nine_Cats\tailoring-clothes-plugin-v2\src\plugin-service\.venv\Scripts\python.exe`

结果：`cv2 4.14.0`，`numpy 2.5.5`，`psd_tools 1.27.0`，`PIL 12.3.0`。Python 3.12 在 `C:\Users\EDY\AppData\Local\Programs\Python\Python312\python.exe`，文件存在。

你看到的 `No Python at '"C:\Users\EDY\AppData\Local\Programs\Python\Python312\python.exe'` 多了一个引号，是 sandbox / `powershell -Command` 嵌套造成的，不是缺解释器。这次运行没有沙箱。请直接执行该 `.venv\Scripts\python.exe`，不要再套一层 `powershell.exe -Command`，不要用 `E:\devtools\Python313\python.exe`，不要用 `py`，不要安装依赖。

在 `src/plugin-service` 下先确认真实 PSD：

`.venv\Scripts\python.exe -c "import tests.test_psd_contour_regression as t; print(t.DEFAULT_2XL); print(t.DEFAULT_2XL.is_file()); print(t.DEFAULT_2XL.stat().st_size)"`

`is_file()` 必须是 True，大小是 23940299。然后按原任务书继续：先在这张真实 PSD 上复现直边台阶并记下改前锚点，再补或收紧一条能失败的检查，再改拟合。优先 `curve_fit.py`。unittest 也用这个解释器：

`.venv\Scripts\python.exe -m unittest tests.test_pattern_notches tests.test_auto_psd`
`.venv\Scripts\python.exe -m unittest tests.test_psd_contour_regression`

禁止：`git add`、提交、把任务标成完成、改 `contracts/`、`manifest.yaml`、`docs/01-需求/`、实现效果图裁剪、调用 SAM、抄参考仓库、改 PSD 原文件、改 Python 安装目录、安装新包。只写本仓库里这次拟合需要的代码和测试。

回复仍要给出：改了哪个函数、真实 PSD 路径、直边改前改后的锚点情况、命令和退出结果。修不好就写还差什么。真实 PSD 测试若跳过，必须写明跳过，不能写成已通过。
