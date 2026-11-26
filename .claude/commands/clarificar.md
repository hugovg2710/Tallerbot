---
description: Revisa como QA un cambio de OpenSpec antes de aplicarlo
argument-hint: <nombre-del-cambio>
---

Lee openspec/changes/$ARGUMENTS/ (proposal, specs, design y tasks), el CLAUDE.md
y las specs vigentes de openspec/specs/ que afecte. No modifiques ningún fichero.
Revisa el cambio como un QA exigente y devuelve una lista numerada de:

1. Ambigüedades: requisitos que admitan dos interpretaciones.
2. Contradicciones con el CLAUDE.md o con specs vigentes.
3. Escenarios que faltan: errores, bordes, concurrencia, zona horaria.
4. Requisitos sin forma clara de comprobarse (test o caso de eval).
5. Tareas de más de 2 horas o sin marcar [yo]/[agente].
   Para cada punto, una pregunta concreta que yo deba responder.
   No propongas la respuesta salvo que te la pida.
