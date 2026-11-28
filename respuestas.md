# Respuestas · Laboratorios 9 a 12

Equipo 6 Luxxos · Proyecto LeadSales

En lugar del archivo ventas.csv usamos los datos de nuestro proyecto integrador con LeadSales. El tablero muestra las cuentas con caída de uso como señal temprana de churn.

## Laboratorio 9 · El experimento del contador

**Predicción:** pensamos que al presionar el botón cinco veces el contador iba a llegar a 5.

**¿Por qué el contador nunca pasa de 1?**
Porque cada vez que presionamos el botón Streamlit vuelve a correr todo el archivo desde arriba. La línea contador = 0 se ejecuta otra vez y el valor se reinicia antes de sumar, entonces siempre se queda en 1.

**¿Dónde tendría que guardarse el valor para que no se pierda?**
En un lugar que no se borre cada vez que el script se vuelve a correr, como una memoria de la sesión que Streamlit guarde aparte de las variables normales. En nuestra app eso lo hacemos con st.session_state para recordar la cuenta elegida y la pantalla.

## Laboratorio 10 · Medición del caché

| | Primera carga | Al mover el filtro |
|---|---|---|
| Sin @st.cache_data | 3.50 s | 2.05 s |
| Con @st.cache_data | 3.18 s | 0.04 s |

**Conclusión:** sin caché la app tardaba lo mismo cada vez que movíamos un filtro porque volvía a leer los datos. Con caché solo la primera carga fue lenta y después respondió casi al instante, porque los datos ya estaban guardados.

## Laboratorio 11 · Bitácora de comparación

| Pregunta | Nuestra respuesta |
|---|---|
| ¿Qué les resultó más fácil en Dash que en Streamlit? | Acomodar las cosas en la pantalla. Con filas y tarjetas pudimos poner los indicadores y las tablas justo donde queríamos. |
| ¿Qué les resultó más difícil o más lento? | Escribir el layout, porque es un árbol con muchos corchetes y paréntesis y es fácil perderse. También hay que escribir más código para lo mismo. |
| ¿Hay algo del wireframe que en Streamlit no pudieron construir y en Dash sí? | Los filtros y los controles arriba de la pantalla, a la par, sin depender de la barra lateral. En Streamlit casi todo se acomoda de arriba hacia abajo. |
| Con lo visto hasta hoy, ¿con cuál se inclinan? ¿Por qué? | Por ahora con Streamlit, porque llegamos más rápido a un tablero que funciona. |

## Laboratorio 12 · Romper el callback a propósito

**Cambiar "color" por "colores" en el Input:** la app sí arranca, pero en la página sale un error que dice que se está usando un objeto que no existe en el Input del callback, con el id colores.

**Agregar un segundo Output("salida2", "children") sin crear el componente:** la app arranca y al abrir la página sale el error de que el Output apunta a un objeto que no existe. Como tampoco cambiamos el return, al correr el callback sale un segundo error: Dash esperaba una lista con un valor para cada salida y la función le regresó un solo texto.

**Cambiar value por options en el Input:** ya no recibe el color elegido, recibe la lista completa de opciones, entonces la página muestra Elegiste: con los tres colores.

## Laboratorio 12 · Cierre de la bitácora

| Pregunta | Nuestra respuesta |
|---|---|
| ¿Qué les resultó más fácil en Dash que en Streamlit? | Controlar qué se actualiza. Con los callbacks solo cambia lo que está conectado y no se vuelve a correr todo el archivo. |
| ¿Qué les resultó más difícil o más lento? | Conectar los callbacks, porque los id tienen que coincidir letra por letra y el orden de los Input tiene que ser el mismo que el de los argumentos. |
| ¿Hay algo del wireframe que en Streamlit no pudieron construir y en Dash sí? | Dar clic en una fila de la tabla y abrir directo el detalle de la cuenta salió más natural en Dash. |
| Con las dos herramientas completas, ¿con cuál se quedan? ¿Por qué? | Con Streamlit, porque para un prototipo que se va a probar con el cliente nos deja avanzar más rápido y el código es más corto y fácil de mantener entre todos. |
