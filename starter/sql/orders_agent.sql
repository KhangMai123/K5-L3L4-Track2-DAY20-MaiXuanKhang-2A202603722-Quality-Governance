CREATE OR REPLACE VIEW serving.orders_agent AS
SELECT o.order_id, c.region, o.status AS order_status, o.amount_vnd,
       left(c.email, 1) || '***@' || nullif(regexp_extract(
           c.email, '^[^@[:space:]]+@((?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,63})$', 1
       ), '') AS masked_email,
       o.delivery_note
FROM silver.orders o
JOIN customers c USING (customer_id)
