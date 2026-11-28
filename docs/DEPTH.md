# 深度登记 · AI/ML

## 功能模块

| 模块 ID | 职责 | 算法与约束 | 核心实现 | 独立测试 |
| --- | --- | --- | --- | --- |
| M1 | return_manifest · 单据规范校验、同版冲突隔离和来源对账 | 退场清点单 | `src/returnrental/return_manifest/service.py` | `tests/test_return_manifest.py` |
| M2 | renter_events · 按收件与标签成熟时点分别回放三套时间窗 | 退场清点单 | `src/returnrental/renter_events/service.py` | `tests/test_renter_events.py` |
| M3 | accessory_signals · 按工艺派生指标、锁定训练窗口尺度和异常边界 | 退场清点单 | `src/returnrental/accessory_signals/service.py` | `tests/test_accessory_signals.py` |
| M4 | shortage_isotonic · 训练主模型、逐单推断并留存可追溯参数 | 退场清点单 | `src/returnrental/shortage_isotonic/service.py` | `tests/test_shortage_isotonic.py` |
| M5 | return_audit · 使用独立校准与留出窗，报告区间覆盖和历史基线 | 退场清点单 | `src/returnrental/return_audit/service.py` | `tests/test_return_audit.py` |
| M6 | yard_mix · 按历史分桶和工位构成报告分布变化 | 退场清点单 | `src/returnrental/yard_mix/service.py` | `tests/test_yard_mix.py` |
| M7 | recount_dispatch · 按多条状态约束和可用容量形成处置单 | 退场清点单 | `src/returnrental/recount_dispatch/service.py` | `tests/test_recount_dispatch.py` |
| M8 | return_evidence · 原子签发、并发拦截和 CSV 守恒导出 | 退场清点单 | `src/returnrental/return_evidence/service.py` | `tests/test_return_evidence.py` |
| M9 | missed_scan · 漏扫单按分区借用全仓证据估计缺件风险并出具拆箱试算 | 退场清点单 | `src/returnrental/missed_scan/service.py` | `tests/test_missed_scan.py` |

## 陷阱登记

| TRAP | 输入情况 | 设计 | 实现 | 测试锚点 |
| --- | --- | --- | --- | --- |
| TRAP-14 | 同修订版本冲突 | 显式边界验证与可定位回执 | `src/returnrental/return_manifest/service.py` | `tests/test_return_manifest.py::test_revision_collision_quarantines_both` |
| TRAP-19 | 异常证据优先于容量条件 | 显式边界验证与可定位回执 | `src/returnrental/recount_dispatch/service.py` | `tests/test_recount_dispatch.py::test_rule_order_is_explicit_when_failures_overlap` |
| TRAP-23 | 迟到记录只有收件后才可见 | 显式边界验证与可定位回执 | `src/returnrental/renter_events/service.py` | `tests/test_renter_events.py::test_event_and_receipt_must_both_be_visible` |
| TRAP-24 | 分配总量与剩余容量守恒 | 显式边界验证与可定位回执 | `src/returnrental/recount_dispatch/service.py` | `tests/test_recount_dispatch.py::test_default_reservation_reconciles` |
| TRAP-32 | 恒定观测列稳健缩放 | 显式边界验证与可定位回执 | `src/returnrental/accessory_signals/service.py` | `tests/test_accessory_signals.py::test_zero_spread_is_well_defined` |
| TRAP-42 | 未来修订隔离 | 显式边界验证与可定位回执 | `src/returnrental/renter_events/service.py` | `tests/test_renter_events.py::test_future_correction_cannot_reach_training` |
| TRAP-43 | 空正例平均精确率 | 显式边界验证与可定位回执 | `src/returnrental/return_audit/service.py` | `tests/test_return_audit.py::test_class_prior_never_explodes` |
| TRAP-44 | 分布外警戒转人工 | 显式边界验证与可定位回执 | `src/returnrental/accessory_signals/service.py` | `tests/test_accessory_signals.py::test_ood_can_veto_a_high_point_forecast` |
| TRAP-53 | 逐笔与批量推断一致 | 显式边界验证与可定位回执 | `src/returnrental/shortage_isotonic/service.py` | `tests/test_shortage_isotonic.py::test_batch_and_singleton_agree` |
| TRAP-54 | 上游变化更新预览指纹 | 显式边界验证与可定位回执 | `src/returnrental/return_evidence/service.py` | `tests/test_return_evidence.py::test_changed_input_rejects_old_preview` |
| TRAP-55 | 缺失数留空与零缺失混为一谈 | 显式边界验证与可定位回执 | `src/returnrental/missed_scan/contracts.py` | `tests/test_missed_scan.py::test_blank_missing_accepted_and_zero_counted_apart` |
| TRAP-56 | 回测单泄漏进拟合样本 | 显式边界验证与可定位回执 | `src/returnrental/missed_scan/service.py` | `tests/test_missed_scan.py::test_backtest_orders_never_enter_fit` |
| TRAP-57 | 晚到补扫污染已截止样本 | 显式边界验证与可定位回执 | `src/returnrental/missed_scan/pooling.py` | `tests/test_missed_scan.py::test_late_rescan_waits_next_period_and_frozen_samples_hold` |
| TRAP-58 | 借用权重不经漏查白拆权衡 | 显式边界验证与可定位回执 | `src/returnrental/missed_scan/pooling.py` | `tests/test_missed_scan.py::test_borrow_balances_missed_and_false_unbox` |
| TRAP-59 | 分区回测劣于全仓仍自动拆箱 | 显式边界验证与可定位回执 | `src/returnrental/missed_scan/service.py` | `tests/test_missed_scan.py::test_zone_worse_than_warehouse_goes_manual_without_minutes` |
| TRAP-60 | 上游补扫更新后旧试算仍被采信 | 显式边界验证与可定位回执 | `src/returnrental/missed_scan/service.py` | `tests/test_missed_scan.py::test_upstream_update_invalidates_trial` |

## 对账与不变量规则

- 清点班组分钟 = 已预留量 + 剩余量。
- 预览绑定输入数据、建模结果和容量参数。签发凭当前版本比较并返回可回放快照。
- 原始交付数量等于接收笔数和隔离笔数之和。
- 拆箱试算班组分钟 = 已预留量 + 剩余量；转人工的漏扫单不占分钟。
- 拆箱试算指纹绑定截止前可见版本与试算参数；上游补扫数据更新后原试算失效，晚到版本留到下一期。
