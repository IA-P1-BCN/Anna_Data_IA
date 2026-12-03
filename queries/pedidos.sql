-- Dataset: pedidos
-- Grano: cada fila es UN PEDIDO (clave: order_id)
--
-- Artículos, pagos y reseñas se agregan por pedido ANTES del JOIN para que
-- cada pedido aparezca una sola vez y la facturación no se infle.

WITH items AS (
    SELECT
        order_id,
        COUNT(*)           AS n_articulos,
        SUM(price)         AS valor_productos,
        SUM(freight_value) AS valor_envio
    FROM order_items
    GROUP BY order_id
),
pagos AS (
    SELECT
        order_id,
        SUM(payment_value)        AS valor_pagado,
        MAX(payment_installments) AS cuotas_max,
        COUNT(*)                  AS n_pagos
    FROM order_payments
    GROUP BY order_id
),
pago_principal AS (
    -- Tipo de pago con mayor importe dentro de cada pedido
    SELECT order_id, payment_type AS tipo_pago
    FROM (
        SELECT
            order_id,
            payment_type,
            ROW_NUMBER() OVER (
                PARTITION BY order_id
                ORDER BY payment_value DESC, payment_sequential
            ) AS rn
        FROM order_payments
    ) t
    WHERE rn = 1
),
resenas AS (
    SELECT order_id, AVG(review_score) AS nota_resena
    FROM order_reviews
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_unique_id,
    c.customer_city                     AS ciudad_cliente,
    c.customer_state                    AS estado_cliente,
    o.order_status                      AS estado_pedido,
    o.order_purchase_timestamp          AS fecha_compra,
    o.order_delivered_customer_date     AS fecha_entrega,
    o.order_estimated_delivery_date     AS fecha_entrega_estimada,
    COALESCE(i.n_articulos, 0)          AS n_articulos,
    COALESCE(i.valor_productos, 0)      AS valor_productos,
    COALESCE(i.valor_envio, 0)          AS valor_envio,
    COALESCE(p.valor_pagado, 0)         AS valor_pagado,
    COALESCE(p.n_pagos, 0)              AS n_pagos,
    p.cuotas_max,
    pp.tipo_pago,
    r.nota_resena
FROM orders o
JOIN customers c        ON c.customer_id = o.customer_id
LEFT JOIN items i       ON i.order_id = o.order_id
LEFT JOIN pagos p       ON p.order_id = o.order_id
LEFT JOIN pago_principal pp ON pp.order_id = o.order_id
LEFT JOIN resenas r     ON r.order_id = o.order_id;
