-- Dataset: catalogo_productos
-- Grano: cada fila es UN ARTÍCULO DENTRO DE UN PEDIDO (clave: order_id + order_item_id)
--
-- Es el mismo grano que order_items. Se enriquece con la categoría (traducida),
-- el vendedor y el cliente mediante JOINs uno-a-uno, que no duplican filas.

SELECT
    oi.order_id,
    oi.order_item_id,
    oi.product_id,
    COALESCE(t.product_category_name_english,
             p.product_category_name,
             'sin_categoria')          AS categoria,
    oi.seller_id,
    s.seller_state                     AS estado_vendedor,
    c.customer_state                   AS estado_cliente,
    o.order_status                     AS estado_pedido,
    o.order_purchase_timestamp         AS fecha_compra,
    oi.price                           AS precio,
    oi.freight_value                   AS envio
FROM order_items oi
JOIN orders o                    ON o.order_id = oi.order_id
JOIN customers c                 ON c.customer_id = o.customer_id
LEFT JOIN products p             ON p.product_id = oi.product_id
LEFT JOIN categoria_traduccion t ON t.product_category_name = p.product_category_name
LEFT JOIN sellers s              ON s.seller_id = oi.seller_id;
