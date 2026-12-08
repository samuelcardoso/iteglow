# RGB do Avell STORM 590 no Ubuntu

Esta pasta reúne a versão local do iteglow, o instalador e o indicador da bandeja. O teclado (`048d:600b`) e a barra de LED (`048d:7001`) são detectados pelo driver HID padrão do Linux. A adaptação parte da versão 0.3.2, commit `c867888cac78e64b2e96c6a7b1ec85fe1398f1ab`. [Projeto original e documentação](https://github.com/JeanElsner/iteglow/tree/c867888cac78e64b2e96c6a7b1ec85fe1398f1ab)

## Instalar o iteglow

```sh
cd /home/samuel/dev/tools/iteglow
sudo apt install ./dist/iteglow_0.3.2+avell3_all.deb
iteglow doctor
```

O diagnóstico deve listar `keyboard` e `lightbar` com acesso de leitura e escrita. O comando `iteglow gui` abre o painel. O botão **Pin for boot & resume…** salva o perfil de referência do painel.

## Instalar ou reinstalar o indicador da bandeja

O indicador usa GTK 3, Ayatana AppIndicator e a extensão **Ubuntu AppIndicators** do GNOME. No Ubuntu deste notebook ela já está habilitada.

```sh
cd /home/samuel/dev/tools/iteglow
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
install -d "$HOME/.local/bin" "$HOME/.config/autostart"
ln -sfn "$PWD/tray/iteglow-tray" "$HOME/.local/bin/iteglow-tray"
install -m 644 tray/iteglow-tray.desktop "$HOME/.config/autostart/iteglow-tray.desktop"
```

O indicador aparece na barra superior no próximo login. Para abri-lo na sessão atual, execute `gio launch "$HOME/.config/autostart/iteglow-tray.desktop"`. O atalho desta cópia usa o caminho de instalação de Samuel.

No menu do ícone, **Ligar tudo** e **Desligar tudo** controlam os dois dispositivos juntos. Em **Teclado** ou **Barra de LED**, use **Ligar**, **Desligar** ou **Escolher cor…** para mudar só aquele dispositivo. Se estiver desligado, a nova cor aparece na próxima vez que você o ligar.

Para mudar a intensidade, abra **Teclado → Brilho** ou **Barra de LED → Brilho**. Use **Aumentar 10 pontos** ou **Diminuir 10 pontos** para um ajuste rápido. Em **Ajustar…**, escolha entre 0% e 100% e clique em **Aplicar**. O teclado aceita passos de 2 pontos percentuais e a barra, de 1 ponto. Se o dispositivo estiver desligado, o indicador guarda o brilho para a próxima vez que você o ligar.

As escolhas feitas na bandeja são salvas automaticamente em `/var/lib/iteglow-tray/`. No reinício e na volta da suspensão, `iteglow-restore.service` recupera a iluminação escolhida para cada dispositivo. O pacote local foi preparado para o Avell STORM 590 de Samuel. O serviço roda como `samuel` e usa o grupo de sistema `iteglow-hid` para acessar os dois controladores antes do login. Na sessão gráfica, o Ubuntu concede acesso ao usuário ativo.

O código do iteglow fica em `src/iteglow/`, as regras do pacote em `debian/` e o código do indicador em `tray/iteglow-tray`. A licença do projeto original fica em [LICENSE](LICENSE).
