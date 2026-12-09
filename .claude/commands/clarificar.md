---
description: Revisa como QA un cambio de OpenSpec antes de aplicarlo
argument-hint: <nombre-del-cambio>
---
Lee openspec/changes/$ARGUMENTS/ (proposal, specs, design y tasks), el CLAUDE.md
y las specs vigentes de openspec/specs/ que afecte. No modifiques ningún fichero.
No ejecutes comandos: si necesitas uno, dame el comando y qué resultado esperas, que lo ejecuto yo.
Revisa el cambio como un QA exigente y devuelve una lista numerada de:
1. Ambigüedades: requisitos que admitan dos interpretaciones.
2. Contradicciones con el CLAUDE.md o con specs vigentes.
3. Escenarios que faltan: errores, bordes, concurrencia, zona horaria.
4. Requisitos sin forma clara de comprobarse (test o caso de eval).
5. Tareas de más de 2 horas.

Filtra antes de preguntar. Pregúntame solo si se cumplen las tres:
- Las respuestas posibles darían un código o un test distinto.
- No lo resuelven los artefactos, el CLAUDE.md, las specs, el código ni algo
  que ya haya decidido.
- Hay al menos dos respuestas razonables; si solo hay una sensata, es obvio.
No me hagas preguntas cuya respuesta sea obvia: si solo hay una respuesta sensata,
no preguntes. Lo obvio que la spec no diga va aparte, en «Doy por hecho»: una línea por
punto, sin pregunta, para que yo corrija lo que no comparta.
No rellenes categorías: omite las vacías y, si no queda ninguna duda, dilo.

Para cada duda, una pregunta concreta que yo deba responder.
No propongas la respuesta salvo que te la pida.
