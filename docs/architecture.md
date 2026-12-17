# Arquitetura — Editor de Vídeos com IA

## Visão geral

Editor de vídeo programático orientado por agentes para montagem, revisão e automação de cortes.

## Componentes planejados

- Entrada e validação: timeline programável, tarefas de agentes, prévia e exportação.
- Núcleo: regras isoladas da interface, para facilitar testes.
- Saída: resultados legíveis para pessoas e, quando fizer sentido, formato estruturado para automação.
- Observabilidade: logs sem segredos e mensagens acionáveis.

## Princípios

- Começar pelo menor fluxo completo.
- Não coletar nem enviar dados sem necessidade explícita.
- Falhar de forma segura e explicar o limite encontrado.
- Manter exemplos reproduzíveis e testes junto do código.
