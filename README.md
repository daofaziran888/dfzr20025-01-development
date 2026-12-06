# 矿产资源开采审批调度服务

接收矿区登记、开采方案与安全核查请求，分配可过期的审批租约并核对回执。

运行 `make setup` 安装依赖，`make run` 启动服务。OpenAPI 规范位于 `/openapi.json`，交互式接口文档位于 `/docs`。运行 `make test` 检查服务契约。

```sh
curl http://127.0.0.1:8000/api/health
curl -X POST http://127.0.0.1:8000/api/dispatch/jobs -H 'Content-Type: application/json' -d '{"reference":"RADIO-017","message":"发送排期"}'
curl -X POST http://127.0.0.1:8000/api/dispatch/claim -H 'Content-Type: application/json' -d '{"worker":"node-01"}'
curl http://127.0.0.1:8000/api/dispatch/jobs
```

用领取响应中的 `id` 与 `token` 向 `POST /api/dispatch/jobs/{id}/ack` 发送完成回执。租约有效期为 60 秒。重复投递相同编号及内容会返回原记录，编号冲突或租约失效返回 HTTP 409。数据保存在 `backend/runtime/`。`POST /api/intake/{模块}` 按各模块的字段契约登记资料。

## 方案审核依据（评估凭据）

方案审核员通过凭据视图取得可带入开采方案的依据明细，受理、复核与补评均从该清单取凭据，实际使用的材料编号写进回执：

- `GET /api/review/credentials?矿区编号=&矿种=&审核日=`：评估凭据视图，按评估日排列，列出评估机构、可采量和有效期，并标出可否受理。
- `POST /api/review/accept`：受理方案审核并选定凭据。送去核对的材料须在该次受理时有效且已确认；重复提交同一笔审核只认第一次选中的凭据。
- `POST /api/review/corrections`：评估机构更正结果。生成新版本（待确认），原凭据转为已更正，仍可查出当时的可采储量和评估机构；已更正的旧报告不得用于新的受理。
- `POST /api/review/reviews/{id}/check` → `/recheck` → `/issue`：经办继续完成原审核的资料核对，复核人凭已受理的依据给出能否继续签发的结果后签发许可。
- `POST /api/review/reviews/{id}/supplement` → 再次送评（`POST /api/intake/reserve` 登记新评估并确认）→ `/reaccept`：未签决定转为补评，待补范围再次送评后凭现行有效凭据重新受理。补发报告须重新确认并重新受理，不能悄悄当成已核对过的材料。
- `GET /api/review/reviews/{id}/receipt`：受理回执，含实际使用的材料编号与受理历史。

```sh
curl -G http://127.0.0.1:8000/api/review/credentials --data-urlencode '矿区编号=ZONE-HN-002' --data-urlencode '矿种=钼矿' --data-urlencode '审核日=2026-12-01'
curl -X POST http://127.0.0.1:8000/api/review/accept -H 'Content-Type: application/json' -d '{"矿区编号":"ZONE-HN-002","矿种":"钼矿","方案编号":"PLAN-HN-50W","申请量":"50万吨","审核日":"2026-12-01","凭据ID":2}'
```
