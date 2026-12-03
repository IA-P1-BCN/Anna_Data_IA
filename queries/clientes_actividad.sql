-- Dataset: clientes_actividad
-- Grano: cada fila es UN CLIENTE REAL (clave: customer_unique_id)
--
-- En Olist, customer_id cambia en cada pedido; la persona real es
-- customer_unique_id. Primero se calcula el gasto por pedido (pagos agregados)
-- y después se agrega por cliente.

WITH pagos AS (
    SELECT order_id, SUM(payment_value) AS valor_pagado
    FROM order_payments
    GROUP BY order_id
),
pedidos_cliente AS (
    SELECT
        c.customer_unique_id,
        c.customer_state,
        c.customer_city,
        o.order_id,
        o.order_purchase_timestamp,
        COALESCE(p.valor_pagado, 0) AS valor_pagado,
        ROW_NUMBER() OVER (
            PARTITION BY c.customer_unique_id
            ORDER BY o.order_purchase_timestamp DESC, o.order_id
        ) AS rn_ultimo
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    LEFT JOIN pagos p ON p.order_id = o.order_id
),
resenas AS (
    SELECT order_id, AVG(review_score) AS nota
    FROM order_reviews
    GROUP BY order_id
)
SELECT
    pc.customer_unique_id,
    MAX(CASE WHEN pc.rn_ultimo = 1 THEN pc.customer_state END) AS estado_cliente,
    MAX(CASE WHEN pc.rn_ultimo = 1 THEN pc.customer_city END)  AS ciudad_cliente,
    COUNT(*)                          AS n_pedidos,
    SUM(pc.valor_pagado)              AS gasto_total,
    MIN(pc.order_purchase_timestamp)  AS primera_compra,
    MAX(pc.order_purchase_timestamp)  AS ultima_compra,
    AVG(r.nota)                       AS nota_media
FROM pedidos_cliente pc
LEFT JOIN resenas r ON r.order_id = pc.order_id
GROUP BY pc.customer_unique_id;
