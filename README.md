![handoff-check，两份同名 bracket.txt 的 SHA-256 摘要不同](assets/overview.png)

# 拷贝完成后，核对交付目录

源目录生成一份 SHA-256 清单，接收端用同一份清单核对副本。多出的文件、内容变动和漏件会分别列出。

## 试跑一次交付校验

在仓库目录运行以下命令。需要 Python 3.11 或更高版本，仅使用标准库。示例在临时目录生成文件，结束后自动清理。

```bash
python handoff_check.py --demo
```

```text
added    assembly.txt
changed  bracket.txt
missing  notes.txt
```

示例中的 `bracket.txt` 保留了原文件名，大小也依然是 11 字节。内容从 `revision A` 改成了 `revision B`，校验因此报出 `changed`。

<details>
<summary>查看这个同名文件的两次摘要</summary>

| 文件内容 | 大小 | SHA-256 的前 12 位 |
| --- | ---: | --- |
| `revision A` 加一个 LF 换行 | 11 字节 | `0b4c0ef885be` |
| `revision B` 加一个 LF 换行 | 11 字节 | `38ff9cf1075f` |

清单保存完整的 256 位摘要，以 64 个十六进制字符表示。

</details>

## 在交付两端使用

**发送端**在源目录整理完成后生成清单，再复制整个目录。

```bash
python handoff_check.py create delivery delivery/manifest.json
```

**接收端**用收到的目录和原始清单复核。添加 `--json` 可把差异交给其他脚本处理。

```bash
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

[![GitHub Actions 测试状态](https://github.com/EchoesAs/handoff-check/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/EchoesAs/handoff-check/actions/workflows/tests.yml)

`python -m unittest discover -v` 覆盖目录迁移、中文路径、同大小修改、异常清单和命令行退出码。

这里把校验范围收在本地文件夹，输出按相对路径归类。涉及云端存储时，可以使用 [rclone checksum](https://github.com/rclone/rclone/blob/master/docs/content/commands/rclone_checksum.md)。

[命令行源码](handoff_check.py) · [测试用例](test_handoff_check.py) · [工程工具首页](https://github.com/EchoesAs)
