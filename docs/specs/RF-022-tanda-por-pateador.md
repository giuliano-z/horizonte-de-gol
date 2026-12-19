# RF-022 · Tanda de penales por pateador

Pedido de Giuliano el 2026-12-19, antes del Trofeo de Campeones (River vs Belgrano).

## Requisitos (EARS)
- CUANDO un destacado de eliminación traiga cinco pateadores por lado, el sistema calculará la
  probabilidad de ganar la tanda con la conversión de cada uno y la usará para el campeón.
- El sistema suavizará cada registro como (convertidos + 0,75·10) / (pateados + 10).
- El sistema calculará la tanda de forma exacta: cinco tiros independientes por lado y, si
  empatan, muerte súbita como moneda.
- MIENTRAS un destacado no traiga pateadores, el sistema seguirá tratando los penales como moneda.

## Comportamiento no deseado
- SI un lado no tiene cinco pateadores, ENTONCES el sistema rechazará el archivo de destacados.
- SI un pateador tiene más convertidos que pateados, ENTONCES el sistema rechazará el archivo.
- SI un destacado trae pateadores sin ser de eliminación, ENTONCES el sistema fallará al arrancar.

## Límites
No incluye arqueros, orden de los pateadores ni suplentes. Los registros salen de prensa.
