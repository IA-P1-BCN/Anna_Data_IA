-- Dataset: vendedores
-- Grano: cada fila es UN VENDEDOR (clave: seller_id)
--
-- Las métricas por pedido (reseña, retraso) se calculan primero a grano
-- vendedor-pedido para que un pedido con 3 artículos del mismo vendedor
-- cuente una sola vez en la nota y en el % de retraso.

WITH vendedor_pedido AS (
    SELECT
        oi.seller_id,
        oi.order_id,
        COUNT(*)        AS n_articulos,
        SUM(oi.price)   AS facturacion
    FROM order_items oi
    GROUP BY oi.seller_id, oi.order_id
),
resenas AS (
    SELECT order_id, AVG(review_score) AS nota
    FROM order_reviews
    GROUP BY order_id
)
SELECT
    s.seller_id,
    s.seller_city                    AS ciudad_vendedor,
    s.seller_state                   AS estado_vendedor,
    COUNT(vp.order_id)               AS n_pedidos,
    COALESCE(SUM(vp.n_articulos), 0) AS n_articulos,
    COALESCE(SUM(vp.facturacion), 0) AS facturacion,
    AVG(r.nota)                      AS nota_media,
    -- Entregado = estado 'delivered' con fecha real, igual que en pedidos y entregas_retrasos
    SUM(CASE WHEN o.order_status = 'delivered'
              AND o.order_delivered_customer_date IS NOT NULL
             THEN 1 ELSE 0 END)      AS n_entregados,
    SUM(CASE WHEN o.order_status = 'delivered'
              AND o.order_delivered_customer_date > o.order_estimated_delivery_date
             THEN 1 ELSE 0 END)      AS n_retrasados
FROM sellers s
LEFT JOIN vendedor_pedido vp ON vp.seller_id = s.seller_id
LEFT JOIN orders o           ON o.order_id = vp.order_id
LEFT JOIN resenas r          ON r.order_id = vp.order_id
GROUP BY s.seller_id, s.seller_city, s.seller_state;
