# handoff-check

给交付目录生成 SHA-256 清单，在另一份拷贝上复核。报告分别列出多出的文件、内容变化的文件和漏掉的文件。

## 试跑

在仓库目录用 Python 3.11 或更高版本运行。示例在临时目录生成文件，结束后自动清理。仅使用标准库。

```bash
python handoff_check.py --demo
```

```text
added    assembly.txt
changed  bracket.txt
missing  notes.txt
```

## 在交付两端使用

在源目录整理完成后创建清单，复制整个目录，再在接收端执行校验。

```bash
python handoff_check.py create delivery delivery/manifest.json
python handoff_check.py verify received received/manifest.json
python handoff_check.py verify received received/manifest.json --json
```

| 项目 | 行为 |
| --- | --- |
| 清单内容 | 格式版本、算法、相对文件名与 SHA-256。可随整个目录移动。分享清单也会分享其中的文件名。 |
| 扫描范围 | 递归处理普通文件，包含隐藏文件、空文件，略过指定清单本身。空目录不计入。遇到符号链接、Windows 重解析点或不能读取的文件会报错。 |
| 文件变化 | 相同内容即使修改时间不同也能通过。同名同大小的文件一旦内容不同就会报出。改名表现为一项新增和一项缺失。 |
| 退出码 | 校验一致为 0，有差异为 1，输入或读取错误为 2。创建时目标清单必须为新文件。 |

目录应在扫描期间保持稳定。请保留一份来源可信的原始清单，作为接收端校验的依据。

## 验证与参考

`python -m unittest discover -v` 覆盖目录迁移、中文路径、同大小修改、异常清单和命令行退出码。

这里把校验范围收在本地文件夹，输出按相对路径归类。涉及云端存储时，可以使用 [rclone checksum](https://github.com/rclone/rclone/blob/master/docs/content/commands/rclone_checksum.md)。
