-- Dataset: geo_estados
-- Grano: cada fila es UN ESTADO DE BRASIL (clave: estado)
--
-- Centro aproximado de cada estado para el mapa del dashboard. geolocation tiene
-- varios puntos por código postal y algunos fuera de Brasil, así que se filtran
-- las coordenadas al rectángulo del país antes de promediar.

SELECT
    geolocation_state  AS estado,
    AVG(geolocation_lat) AS lat,
    AVG(geolocation_lng) AS lng,
    COUNT(*)           AS n_puntos
FROM geolocation
WHERE geolocation_lat BETWEEN -34 AND 6
  AND geolocation_lng BETWEEN -74 AND -34
GROUP BY geolocation_state;
