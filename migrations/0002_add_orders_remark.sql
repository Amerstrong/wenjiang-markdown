-- 为 D1 orders 表新增可选订单备注字段
ALTER TABLE orders ADD COLUMN remark VARCHAR(255) DEFAULT NULL;
