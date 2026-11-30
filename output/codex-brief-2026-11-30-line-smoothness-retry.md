退回重做。文件在本机，你上次查错了路径。

你执行的 `Test-Path` 用的是：

`E:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作_拼版\2XL.psd`

`未制作` 和 `拼版` 之间的目录分隔符被写成了下划线。正确路径是问题说明第 3 节和 `src/plugin-service/tests/test_psd_contour_regression.py` 里 `DEFAULT_2XL` 的原样字符串。验收方已用 Python 确认：

- exists: True
- size: 23940299
- path: `e:\Nine_Cats_document\11.13 生产文件画路径\11.13 生产文件画路径\未制作\拼版\2XL.psd`

`PSD_AUTO_SOURCE` 可以不设，测试会用 `DEFAULT_2XL`。

继续原任务书，不要停在「文件不存在」。检查路径时在 `src/plugin-service` 下运行：

`py -3 -c "import tests.test_psd_contour_regression as t; print(t.DEFAULT_2XL); print(t.DEFAULT_2XL.is_file()); print(t.DEFAULT_2XL.stat().st_size)"`

不要在 PowerShell 双引号里手写这段中文路径。文件存在，禁止用合成图宣布修好。

其余要求不变：先用这张真实 PSD 复现直边台阶，再只改让这条直边收成直线、弧线变顺所需要的拟合代码，优先 `curve_fit.py`。先补或收紧一条能失败的检查，再改拟合。跑原任务书里的 unittest。不 `git add`，不提交，不把 P-09 或任何任务标成「完成」。不改 `contracts/`、`manifest.yaml`、`docs/01-需求/`。不实现效果图部位裁剪，不调用 SAM。不抄参考仓库。

回复仍要给出：改了哪个函数、真实 PSD 路径、直边改前改后的锚点情况、命令和退出结果。修不好就写还差什么。
