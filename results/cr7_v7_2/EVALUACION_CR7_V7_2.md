# CR7 v7.2 — Anatomía facial. Resultado de la iteración 1

Fecha: 2026-12-07. Iteración 2 (cabello por guías, orejas sólidas, surco nasolabial). Estado: **experimento no verificado**. No es un Digital Human terminado; no hay identidad ni fotorrealismo comprobados.

## Qué se conservó

`CR7_v7_1.blend` no se tocó. SHA256 verificado `57d6ed7e3746be59c7a17638fd51307ecc032c019a86e9065b30fca1c8c979c4`. v7.2 se copia independiente: `results/cr7_v7_2/CR7_v7_2.blend`, SHA256 de la iteración 2 `3bdae01d4c64f52fe7bdd47c4abe8bf8d92943057e4b5dc2e4cdd1233f04a1fb` (iteración 1: `1e4746fa…`).

## Montaje A/B

Mismo encuadre y luces para ambas versiones: tres luces de área neutras (key/fill/rim), mundo azul oscuro, Cycles CPU 48 spp, AgX Medium High Contrast, 700×875, lentes 85 mm. Las cámaras se colocan a una distancia fija del centro de la cabeza; no se reencuadra por render. Hoja comparativa: `ab/AB_v71_vs_v72.png`.

## Cambios estructurales medidos

- Una sola malla de cabeza: 58 466 vértices, 58 688 caras, 0 aristas de borde y 0 no manifold.
- Proporción anchura/altura 0,673; ojos a 49,5 % de la altura del cráneo (criterio craneométrico).
- Cuello separado con ensanche hacia trapecio; sin cordones sueltos.
- Ojos con esclerótica, iris, pupila y casquete corneal independientes; raycast de laboratorio confirma que el primer impacto frontal es el iris, no la piel.
- Labios como superficies, no curvas; párpados como bandas de espesor con pestañas.

## Comparación visual honesta

| Criterio | v7.1 | v7.2 iteración 1 | Veredicto |
|---|---|---|---|
| Proporción del cráneo | cráneo alargado, mentón puntiagudo | más ancho y con ángulo mandibular | **mejor** |
| Ojos/órbitas | ojos saltones sobre la piel, párpado ausente | ojos alojados y con apertura | **mejor** |
| Cuello | cordones triangular flotando sobre el torso | cuello y trapecio unidos | **mejor** |
| Orejas | elipse aplastada | lámina sólida con concha, hélice y conducto | **mejor** |
| Cabello/línea frontal | mechones en peine, casco | 1.100 guías reales sobre cuero oscuro, sin casco; línea aún regular | **mejor**, todavía artificial |
| Nariz | dorso pegado a la cara | pirámide y ala, surco nasolabial iniciado | leve mejor |
| Boca | labios dibujados | labios con volumen, aún finos y rígidos | leve mejor |
| Iluminación/ruido | sobreexpuesta y con ruido | sin ruido visible, contraste controlado | **mejor** |

Conclusión de la iteración 2: se elimina el casco (1.100 guías con grosor real), la oreja deja de ser una elipse (lámina con concha y conducto) y la proporción sube a 0,72 ancho/alto. Persisten: la línea frontal demasiado regular, el tercio inferior de la cara largo, ojos pequeños y ausencia de poros/textura real. **Sigue sin superar la prueba de mejora visible en todos los puntos**: es una base anatómica más honesta, no un Digital Human. No avanzar a manos.

## Defectos encontrados durante el proceso (registro de aprendizaje)

1. Tres errores de signo consecutivos en el eje frontal: los rasgos se aplicaban en la nuca y los ojos/labios quedaron detrás de la piel. Afectaban a `surf_point` y a la malla. Corregido unificando una sola fórmula de superficie.
2. El material de piel heredado acumulaba nodos de bump al reejecutar el script; eso aplastaba el relieve. Ahora se limpian los nodos antes de añadir el micro-relieve.
3. El recorte del casquete del iris eliminaba todos los vértices (0 vertex). Añadida aserción de conteo.
4. El párpado montado sobre el globo tapaba el ojo entero en algunos ángulos. Ahora se verifica por raycast antes de guardar.

Estos defectos confirman la regla: que el script termine no prueba que la geometría sea correcta.

## Próximos pasos concretos (iteración 3)

1. Acortar el tercio inferior (mentón 4–6 mm más arriba) para corregir la cara alargada.
2. Aumentar el globo ocular y reducir la distancia intercantal; añadir fondo de saco y carúncula.
3. Añadir textura de piel por mapas (poros, rojeces) en lugar de solo color plano.
4. Perfilar la línea frontal con mechones individuales más largos y zonas de transición.
5. Solo después de aprobar el A/B facial, pasar a manos.
