# CR7 v7.1 — reconstrucción de cabeza

**Misión:** CR7-V7.1-HEAD-001  
**Estado:** ejecución parcial; propuesta no verificada.  
**Fuente preservada:** v6 y `CR7_v7.blend` de auditoría, ambos con SHA256 `91dfeca5ab24ab013be3f5c3cc0c96498053195ca9bc7cab7f95833d3cfd8be6`.  
**Nuevo archivo:** `CR7_v7_1.blend`.

## Intervención realizada

- Se sustituyeron los volúmenes faciales independientes por `HeadIntegrated`, una malla paramétrica de 12.416 vértices y 12.290 polígonos.
- Cráneo, mandíbula, mentón, pómulos, frente, cejas, nariz, órbitas, mejillas y labios están desplazados en una superficie continua.
- Se conservaron ojos, párpados, cejas, orejas y cabello; el cuello existente no se reconstruyó.
- Piel con variación procedural de color, SSS, rugosidad y microrelieve de poros.
- Shape keys: Basis, Smile, Concentration, Tension, BrowRaise y EyesClosed.
- Colección independiente `Cabeza_v7_1` con 36 objetos.

## Control técnico

- BLEND abre sin errores.
- Malla cerrada: **0 aristas no manifold**.
- Volumen firmado positivo: `0.0311819314`.
- Se corrigieron durante el proceso normales invertidas, una parametrización planar accidental, polos abiertos y microrelieve excesivo. Los renders finales corresponden a la última versión.
- Existen seis vistas: frontal, perfil izquierdo, perfil derecho, tres cuartos, ojos y nariz/boca.

## Evaluación visual

La cabeza integrada mejora la continuidad del rostro y elimina la lectura de esferas superpuestas. Sin embargo:

- El resultado continúa siendo **estilizado**, no fotorrealista.
- La silueta y el perfil no constituyen una demostración de semejanza con Cristiano Ronaldo.
- El cabello conserva una silueta de casquete y mechones simples.
- La boca, las órbitas y la transición del cuello requieren escultura más fina.
- Los poros son procedurales; no son un escaneo ni una textura capturada.
- Las expresiones existen como controles, pero no han sido evaluadas en renders ni rig facial.

## Decisión

**No avanzar a manos.** La evaluación facial no alcanza el criterio de humano digital realista. La versión se conserva como experimento aislado y no se publica como Maestro verificado ni se marca como identidad verificada.

## Próxima iteración

1. Escultura facial más fina de sienes, órbitas, pómulos y mandíbula.
2. Integrar cuello y cabello sin casquete esférico.
3. Evaluar los cinco shape keys con renders.
4. Comparar A/B contra v6 y la referencia desde cámara comparable.
5. Solo después valorar manos o torso.

## Lección transferible

Una malla continua y shape keys no equivalen a realismo. El control de calidad debe incluir silueta, integración, materiales y evaluación visual; los polígonos son una condición técnica, no una prueba de semejanza.
