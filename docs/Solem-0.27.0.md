# Solem 0.27.0

- Novo comparativo ilustrado pronada/supinada no site e no APK (WebP local, 80 KB). Mantidos os controles da animação vetorial.
- Campos do registro de treino persistidos como rascunho local por conta/formulário. Não inserem registros no servidor. Ao salvar com sucesso, o rascunho correspondente é removido.
- Relógios persistem início, tempo acumulado e estado. A contagem usa relógio monotônico: voltar de outro app não reinicia nem depende dos quadros da animação. Pausar e reiniciar cancelam o agendamento antigo.
- Temporizador agenda um alarme exato e toca em serviço de áudio em primeiro plano, independentemente da tela, por até 60 segundos. Botão Parar alarme na notificação e no aplicativo. Usa volume de alarme e foco de áudio temporário; não altera o volume do aparelho nem burla Não perturbe.
- Rota do app é recuperada depois de recriação. Rascunhos são isolados por conta; troca de conta cancela os alarmes anteriores.

## Primeiro uso do temporizador

1. Permita **Alarmes e lembretes** e **notificações** pelos botões no painel.
2. Em **Ajustar volume do alarme**, confira que o volume está audível.
3. Inicie um descanso de 10 segundos e abra o YouTube: o alerta deve tocar com Parar alarme na notificação. Volte e confira os campos do treino.

O Android exige autorização para alarmes exatos nas versões recentes: [documentação oficial](https://developer.android.com/develop/background-work/services/alarms). A reprodução usa [serviço de mídia em primeiro plano](https://developer.android.com/develop/background-work/services/fgs/service-types#media).

## Validação e limites

Build Android e testes JVM, incluindo simulação de perda do processo, retomada do rascunho, pausa/retomada, token de alarme cancelado, falha de gravação e isolamento entre contas. Guia web testado sem modificar registros. Sem aparelho/emulador conectado: volume, interação com YouTube e políticas de bateria Samsung precisam de conferência no dispositivo. Reiniciar o celular pausa os relógios de outra inicialização; não há reagendamento após reboot ou encerramento forçado pelo sistema de configurações.
