# ProtoFuzz - 序列化协议安全测试工具

一款用于测试序列化协议解析库健壮性的模糊测试 CLI 工具。

## 功能特性

- 支持多种序列化协议：Protobuf、Thrift、Avro
- 多语言解析器测试：Python、Go、Java
- 自动生成畸形二进制数据流
- 捕获崩溃、断言失败、内存错误等异常
- 生成健壮性评分和详细崩溃报告

## 安装

```bash
pip install -e .
```

## 快速开始

```bash
# 运行 Protobuf 模糊测试
protofuzz run --protocol protobuf --schema schemas/test.proto --iterations 1000

# 运行所有协议测试
protofuzz run --all --iterations 500

# 查看报告
protofuzz report
```

## 项目结构

```
src/protofuzz/
├── cli.py              # CLI 入口
├── fuzzer/             # 模糊测试核心
├── protocols/          # 协议支持
├── executors/          # 多语言执行器
└── reporter/           # 报告生成
```
