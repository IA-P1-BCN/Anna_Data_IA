-- Dataset: entregas_retrasos
-- Grano: cada fila es UN ESTADO DEL CLIENTE EN UN MES (clave: estado_cliente + anio_mes)
--
-- Solo pedidos entregados (con fecha real de entrega). El mes es el de la compra.
-- La tabla orders ya tiene grano pedido, así que agregar directamente es seguro.

SELECT
    c.customer_state                                     AS estado_cliente,
    DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m')     AS anio_mes,
    COUNT(*)                                             AS n_entregados,
    SUM(CASE WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
             THEN 1 ELSE 0 END)                          AS n_retrasados,
    AVG(TIMESTAMPDIFF(HOUR, o.order_purchase_timestamp,
                      o.order_delivered_customer_date)) / 24.0
                                                         AS dias_entrega_medio,
    AVG(TIMESTAMPDIFF(HOUR, o.order_delivered_customer_date,
                      o.order_estimated_delivery_date)) / 24.0
                                                         AS dias_margen_medio
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY c.customer_state, DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m');
