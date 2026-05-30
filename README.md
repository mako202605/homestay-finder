---
AIGC:
    Label: "1"
    ContentProducer: 001191110102MACQD9K64018705
    ProduceID: 7629262527683313926-data_volume/files/所有对话/主对话/homestay-finder/README.md
    ReservedCode1: ""
    ContentPropagator: 001191110102MACQD9K64028705
    PropagateID: 4038978812516028#1780127993779
    ReservedCode2: ""
---
# 特色民宿搜索 MCP Server

搜索和推荐国内特色民宿的 MCP 服务，覆盖景区民宿、古镇客栈、乡村精品民宿等。

## 功能特点

- **结构化搜索**：按城市、关键词、景点、价格等条件搜索民宿，返回名称、价格、地址、图片、预订链接
- **AI语义推荐**：用自然语言描述需求，AI理解意图并推荐最匹配的特色民宿，包含风格、设施、景观等维度详情

## 工具列表

### search_homestay
搜索特色民宿，返回民宿列表。

**参数：**
- `dest_name`（必填）：目的地，如"大理""莫干山""三亚"
- `key_words`（选填）：关键词，如"海景""亲子""山景""温泉"
- `poi_name`（选填）：附近景点名称，如"洱海""灵隐寺"
- `check_in_date`（选填）：入住日期，格式YYYY-MM-DD
- `check_out_date`（选填）：退房日期，格式YYYY-MM-DD
- `max_price`（选填）：最高价格（人民币），0表示不限
- `sort`（选填）：排序方式（distance_asc/rate_desc/price_asc/price_desc/no_rank）

**示例：**
```
search_homestay(dest_name="大理", key_words="海景", max_price=500)
search_homestay(dest_name="杭州", poi_name="西湖")
```

### recommend_homestay
AI语义推荐特色民宿，返回带风格/设施/景观维度的详细推荐。

**参数：**
- `query`（必填）：自然语言需求描述

**示例：**
```
recommend_homestay(query="莫干山带院子能烧烤的亲子民宿，要有山景")
recommend_homestay(query="丽江古城附近有纳西风格的小院民宿，适合两个人安静住几天")
```

## 环境变量

| 变量名 | 必填 | 说明 |
|--------|------|------|
| `FLYAI_API_KEY` | 是 | 飞猪AI开放平台API Key |
| `FLYAI_SIGN_SECRET` | 是 | 飞猪AI开放平台签名密钥 |

获取方式：访问 https://flyai.open.fliggy.com/ 注册并申请API Key

## 运行

```bash
pip install -r requirements.txt
export FLYAI_API_KEY="your-api-key"
export FLYAI_SIGN_SECRET="your-sign-secret"
python server.py
```

---

> 本内容由 Coze AI 生成，请遵循相关法律法规及《人工智能生成合成内容标识办法》使用与传播。
