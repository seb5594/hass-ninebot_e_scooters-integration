# Ninebot E-Scooters

[🇬🇧 English](../README.md) · [🇩🇪 Deutsch](README.de.md) · [🇧🇷 Português](README.pt-BR.md) · [🇮🇹 Italiano](README.it.md)

> [!IMPORTANT]
> **Até agora só 3 de 14 grupos de modelos foram verificados em hardware real.** Você tem outro?
> Então [conte em dois minutos se ele funciona](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml).
> É um formulário curto, e um relato de que tudo funciona ajuda tanto quanto um relato de bug.

Integração local do Home Assistant para patinetes elétricos Ninebot/Segway e modelos Xiaomi
compatíveis. Tudo funciona via Bluetooth, sem nuvem. Só os patinetes Xiaomi mais recentes precisam,
uma única vez durante a configuração, da chave da conta Xiaomi do proprietário.

O dispositivo de referência é um Xiaomi 1S com BLE 1.29 e DRV 1.28. Um Xiaomi Pro 2 (só telemetria)
e um Ninebot E2 Pro (com a trava como único controle) também estão verificados em hardware. Os
outros perfis são experimentais e precisam de retorno de quem tem o hardware. A integração mantém
aberta uma sessão Bluetooth que funciona e reutiliza as chaves salvas.

## Modelos e firmware

| Modelo / família | Protocolo / firmware | Recursos | Status |
| --- | --- | --- | --- |
| Xiaomi 1S | 5A A5, BLE129 / DRV1.28 | Telemetria e controles protegidos | Dispositivo de referência |
| Xiaomi Pro 2 | 5A A5, BLE129 | Telemetria | Verificado em hardware · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Mi%20Electric%20Scooter%20Pro%202) |
| Xiaomi Essential | 5A A5, BLE129 | Telemetria | Teste em hardware pendente · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Mi%20Electric%20Scooter%20Essential) |
| Xiaomi M365, display de quatro pontos | 55 AA sem criptografia | Telemetria | Teste em hardware pendente · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20M365%20%28four-dot%20display%29) |
| Xiaomi M365 Pro | 5A A5, BLE110/122 | Telemetria | Teste em hardware pendente · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20M365%20Pro) |
| Xiaomi 4 Ultra | Chave da conta Xiaomi ([notas](XIAOMI_KEY_LOGIN.md)) | Telemetria somente leitura | Experimental, ainda sem relato · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra) |
| Xiaomi 4 Pro (2nd Gen) / 5 / 5 Pro / 5 Max | Chave da conta Xiaomi ([notas](XIAOMI_KEY_LOGIN.md)) | Telemetria somente leitura | Experimental, ainda sem relato · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Pro%20%282nd%20Gen%29%20%2F%205%20%2F%205%20Pro%20%2F%205%20Max) |
| Ninebot ES1 / ES2 / ES3 / ES4 | 5A A5, BLE109/110 | Registradores somente leitura | Experimental · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20ES1%20%2F%20ES2%20%2F%20ES3%20%2F%20ES4) |
| Ninebot Max G30 / G30P / G30D / G30E / G30LP / G30LE / G30LD | 5A A5, BLE110/113/114 | Registradores somente leitura | Experimental · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20Max%20G30%20family) |
| Ninebot E22 / E25 / E45 | 5A A5, BLE209/213 | Registradores somente leitura | Experimental · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20E22%20%2F%20E25%20%2F%20E45) |
| Ninebot E2 Pro | 5A A5, handshake no painel, registradores do ESC e da bateria ([notas](E2_PRO_RESEARCH.md)) | Registradores e trava; com BlueZ local precisa de `LEAutoSecurity=false` ou de um proxy ESPHome ativo | Verificado em hardware · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20E2%20Pro) |
| Ninebot F20 / F25 / F30 / F40 / F65 | 5A A5, BLE307, endereço de PC | Registradores somente leitura | Experimental · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20F20%20%2F%20F25%20%2F%20F30%20%2F%20F40) |
| Ninebot Max G2 / D18 / D28 / D38 | 5A A5, serviço serial Ninebot | Registradores somente leitura | Experimental, ainda sem relato · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20Max%20G2%20%2F%20D18%20%2F%20D28%20%2F%20D38) |
| Ninebot F3 / F3 Pro / Max G3 | 5A A5, numeração de placas VCU | Registradores VCU somente leitura | Experimental, ainda sem relato · [relatar](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Ninebot%20F3%20%2F%20F3%20Pro%20%2F%20Max%20G3) |

Essas versões de BLE vêm de implementações públicas. Elas não garantem compatibilidade com
todas as variantes de região, painel ou firmware. Não são suportados o Xiaomi BLE132 com 5A AB,
todos os outros Xiaomi das séries 3, 4 e 6, o Xiaomi Elite e o 5 Plus e as séries Ninebot F2, E2 e
E2 Plus, ZT3, GT e P. Anotações de modelos no catálogo de pesquisa não significam suporte.

Os patinetes Ninebot informam nível de bateria, corrente, tensão, temperaturas da bateria e a
palavra de status. Autonomia, hodômetro, firmware, erros e saúde da bateria são consultados aos
poucos. Velocidade atual (exceto no E2 Pro), baterias externas do ES e controles de escrita para
Ninebot (exceto a trava do E2 Pro) ainda não foram implementados. Sensores para os quais um modelo
Ninebot não fornece valores não são criados; um valor que o patinete não informa fica como
desconhecido.

### Ninebot F3, F3 Pro e Max G3

Esta geração numera as placas de outro jeito e guarda os valores numa unidade de controle do
veículo (VCU). A integração lê nível de bateria, autonomia restante e hodômetro em toda
consulta; temperatura, códigos de erro e, quando a bateria tem placa própria (F3), tensão,
corrente, capacidade e ciclos de carga vêm aos poucos. Um patinete configurado como
**Automático** é reconhecido pela placa que responde e aparece como "Ninebot F3 / Max G3".

O patinete guarda **uma única** senha de sessão. Há dois jeitos de conectar:

- **Parear com o botão liga/desliga.** O Home Assistant define a própria senha. Depois o app
  Segway precisa ser pareado de novo, o que por sua vez substitui a senha do Home Assistant.
  Donos relatam que esta geração muitas vezes ignora o toque no botão, então podem ser
  necessárias várias tentativas.
- **Usar a senha do app Segway.** Informe-a como **Senha do patinete** durante a configuração ou
  depois em **Configurar** (32 caracteres hexadecimais). O Home Assistant então entra como o app faz
  e os dois continuam funcionando. A senha nunca sai do celular, então precisa ser lida de uma
  captura Bluetooth ou de um backup do celular;
  [ha-ninebot](https://github.com/BobMcGlobus/ha-ninebot) e
  [ha-segway-ninebot](https://github.com/camilo-sx/ha-segway-ninebot) publicam ferramentas para
  isso.

### Xiaomi 4 Ultra, 4 Pro (2nd Gen), 5, 5 Pro e 5 Max

Estes patinetes não podem ser pareados com um botão. Eles só respondem a quem tem a chave deles, e
essa chave fica guardada na conta Xiaomi do proprietário. Adicione primeiro o patinete no app
Mi Home. A janela de configuração do Home Assistant então busca a chave uma única vez:

1. Escaneie o código QR ou abra o link e autorize o login com a conta que adicionou o patinete. O
   Home Assistant nunca vê a sua senha e depois esquece o login.
2. Digite o PIN que você definiu para o patinete no Mi Home. Ele desbloqueia a chave e não é
   armazenado.

A partir daí, tudo fica local. Se você já leu a chave com outro programa, pode informar essa
diretamente. Quando o patinete é adicionado de novo no Mi Home, a chave dele muda. O Home Assistant
então pede a nova.

- **Somente leitura:** a integração lê nível de bateria, autonomia, hodômetro, tensão, corrente,
  temperaturas, saúde da bateria, ciclos de carga, distância percorrida, modo de pilotagem e código
  de erro. Ela não pode ligar, desligar nem alterar nada. O patinete não transmite a velocidade
  atual.
- **O Mi Home continua funcionando:** o patinete aceita apenas uma conexão Bluetooth por vez. Por
  isso, o Home Assistant só permanece conectado enquanto os valores mudam e verifica um patinete
  estacionado a cada cinco minutos.
- **Desligado, ele repete os valores anteriores:** o patinete ainda responde, mas com os últimos
  valores que mediu. Por isso, valores que não mudam há dez minutos são
  [marcados como memorizados](#conexão-e-valores). O carregamento só é detectado enquanto ele está
  ligado.

Outros projetos demonstraram, em patinetes reais, que isso funciona para todos esses modelos, exceto
o 4 Ultra. Tudo o que se sabe sobre o 4 Ultra aponta para o mesmo protocolo, mas ninguém confirmou
isso ainda. Se você tiver um,
[me conte como foi](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=scooter-report.yml&model=Xiaomi%20Electric%20Scooter%204%20Ultra).
[XIAOMI_KEY_LOGIN.md](XIAOMI_KEY_LOGIN.md) descreve o que já foi comprovado e o que ainda não foi.

## Instalação

Requisitos: **Home Assistant 2023.2 ou mais recente** e um adaptador Bluetooth ou um proxy
Bluetooth ESPHome ativo. Desconecte outros apps do patinete antes da configuração. O Home Assistant
anterior à 2026.6 não consegue pedir uma busca ativa avulsa, e o anterior à 2026.8 não consegue
reaproveitar o último anúncio visto. Nesse caso a integração espera o próximo anúncio do patinete, e
a conexão pode demorar um pouco mais.

1. Instale pelo HACS ou pelo Marketplace (veja abaixo), ou manualmente pelo terminal do Home
   Assistant (SSH ou app Terminal). Estes comandos baixam a release mais recente:

   ```bash
   cd /config
   mkdir -p custom_components/ninebot_e_scooters
   wget -O /tmp/ninebot_e_scooters.zip \
     https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases/latest/download/ninebot_e_scooters.zip
   unzip -o /tmp/ninebot_e_scooters.zip -d custom_components/ninebot_e_scooters
   rm /tmp/ninebot_e_scooters.zip
   ```

   Depois reinicie o Home Assistant. As versões anteriores estão nas
   [releases](https://github.com/seb5594/hass-ninebot_e_scooters-integration/releases).
2. Ligue o patinete. O Home Assistant geralmente o encontra sozinho e o oferece em **Configurações →
   Dispositivos e serviços**. Se não, escolha ali **Adicionar integração** e procure por **Ninebot
   E-Scooters**. Selecione o modelo certo e marque os sensores adicionais que quiser (veja abaixo).
3. Aperte o botão liga/desliga uma vez, rapidamente, só quando o aviso de pareamento aparecer
   no centro da tela. Os patinetes Xiaomi mais recentes pedem, em vez disso,
   [a chave deles](#xiaomi-4-ultra-4-pro-2nd-gen-5-5-pro-e-5-max).

HACS e Marketplace: procure **Ninebot E-Scooters** no HACS (Home Assistant 2026.10 e
anteriores) ou em **Configurações → Marketplace** (2026.11 e posteriores), ou use o botão
**HACS · Marketplace** do README em inglês, e baixe; a release mais nova é instalada. Se a busca
não encontrar, adicione antes, no mesmo lugar,
`https://github.com/seb5594/hass-ninebot_e_scooters-integration` como repositório personalizado
(categoria **Integration**). O `ninebot_e_scooters.zip` traz a integração direto na raiz do ZIP
e serve tanto para o HACS quanto para a instalação manual.

**Migrando do `xiaomi_scooter`:** o novo domínio técnico é `ninebot_e_scooters`. Não é uma
atualização automática da entrada de configuração antiga. Faça antes um backup do Home
Assistant, anote os IDs de entidade atuais e remova a integração antiga. Apague a pasta do
componente antigo, instale o novo e configure o patinete de novo. O pareamento precisa ser
confirmado outra vez. Depois confira os IDs de entidade e as automações. As duas integrações
não podem se conectar ao mesmo patinete ao mesmo tempo. Não edite à mão os arquivos em
`.storage`.

Os patinetes são reconhecidos pelos dados que o módulo Bluetooth transmite e não só pelo nome, então
um patinete renomeado também é encontrado. Se nenhum dispositivo aparecer: procure de novo, ou
informe o endereço Bluetooth e o nome Bluetooth anunciado exato. O nome faz parte da criptografia e
pode ser diferente do nome que você deu ao dispositivo.

Se outro patinete ocupar o lugar do atual, escolha **Reconfigurar** no menu da integração (Home
Assistant 2024.4 ou mais recente). O intervalo de consulta e os sensores adicionais continuam como
estão.

## Conexão e valores

O intervalo de consulta padrão é de dez segundos; as opções permitem de cinco a 120 segundos.
Para um patinete parado, 20–30 segundos costuma bastar.

Uma sessão que funciona fica aberta, exceto nos
[patinetes Xiaomi mais recentes](#xiaomi-4-ultra-4-pro-2nd-gen-5-5-pro-e-5-max). Depois de uma
interrupção, a próxima tentativa precisa de um novo anúncio Bluetooth. Um Ninebot que ainda lembra
a senha do primeiro pareamento é conectado com ela, sem apertar o botão liga/desliga. As outras
sessões salvas são conferidas primeiro com uma leitura criptografada. Timeouts não substituem a
chave do app. Falhas repetidas aumentam a pausa; um pareamento não confirmado é tentado de novo
depois de no mínimo um minuto. Isso serve para reduzir reconexões desnecessárias. Sons de conexão
disparados pelo firmware ainda podem acontecer.

Nível de bateria, capacidade, tensão, corrente e potência, o hodômetro, a autonomia informada pelo
patinete, o estado de carregamento e a conexão são sempre criados. Os demais sensores vêm em grupos
que começam desativados, porque quase não mudam com o patinete parado: dados de pilotagem (incluindo
a estimativa de autonomia de referência do 1S), temperaturas, saúde da bateria, informações do
dispositivo e códigos de status brutos. Marque-os na configuração ou depois em **Configurar**;
desmarcar um grupo remove os sensores dele. Nos modelos Xiaomi que não precisam de chave, a
autonomia informada, as tensões das células e o número de série começam desativados; você pode
ativá-los na página do dispositivo.

A página do dispositivo também mostra o modelo e o firmware. Versões, número de série e data de
fabricação da bateria são lidos de novo depois de cada nova conexão, nos patinetes Xiaomi mais
recentes uma vez por dia. Assim, uma atualização de firmware ou uma bateria nova aparece sozinha.

Cada valor medido traz `value_is_cached`, que é `false` enquanto o patinete fornece leituras. Quando
a conexão cai ou nada de novo chega por dez minutos, os últimos valores continuam visíveis:
`value_is_cached` passa a `true` e `last_live_telemetry` indica quando eles foram lidos. O estado
"Carregando" é a única exceção: dez minutos após a última leitura ele passa a ser desconhecido,
porque o patinete pode ter sido desconectado do carregador nesse intervalo. A autonomia de
referência do 1S é uma estimativa simples a partir da porcentagem da bateria.

Trava, luz traseira, recuperação de energia, modo de pilotagem e controle de cruzeiro ficam
restritos ao perfil confirmado do Xiaomi 1S. O Ninebot E2 Pro também pode ser travado e
destravado; todos os outros modelos são somente leitura e não têm controles. Os controles
precisam de telemetria atual com o patinete parado e de confirmação por leitura.

### Ninebot E2 Pro com BlueZ

O E2 Pro também se apresenta como teclado Bluetooth (HID). O BlueZ pede pareamento assim que
percebe isso, o patinete recusa e a conexão cai. A integração mostra um aviso de reparo quando
isso acontece. Use uma destas opções:

- um proxy Bluetooth ESPHome com `active: true`, mais perto do patinete do que o adaptador; ou
- no host do Bluetooth, `LEAutoSecurity=false` na seção `[General]` de
  `/etc/bluetooth/input.conf`, e depois reinicie o serviço Bluetooth.

Detalhes em [E2_PRO_RESEARCH.md](E2_PRO_RESEARCH.md).

Em standby, o E2 Pro mantém o Bluetooth ligado, mas o controlador para de responder. A
integração então mantém a conexão aberta e pergunta de novo a cada 30 segundos, porque cada
conexão nova faz o patinete apitar. Os últimos valores continuam aparecendo até ele acordar.

## Quando a conexão trava

- Desconecte outros apps Bluetooth; mantenha o patinete ligado e perto do adaptador durante o
  pareamento.
- Confira o nome Bluetooth exato, o modelo e o firmware.
- Aperte o botão só depois do aviso e espere a pausa entre tentativas.
- Não recarregue a integração várias vezes nem apague a chave salva.
- Baixe o diagnóstico pelo menu da integração e informe modelo, BLE/DRV, adaptador/proxy e o
  que aconteceu.

Ative o log de depuração se precisar:

```yaml
logger:
  logs:
    custom_components.ninebot_e_scooters: debug
```

## Verificar a compatibilidade e ajudar

1. Anote modelo, região e versão de BLE/DRV/BMS no app do fabricante.
2. Escolha o perfil certo e, no começo, confira só a telemetria. Compare nível de bateria,
   tensão, temperatura e hodômetro com o app do fabricante; use os apps um de cada vez.
3. Teste um reinício do Home Assistant, um reinício do patinete e uma breve perda de alcance.
4. [Crie um relato de modelo](https://github.com/seb5594/hass-ninebot_e_scooters-integration/issues/new?template=model-support.yml):
   inclua o resultado, firmware, adaptador/proxy e o diagnóstico sem dados pessoais.

Se o seu modelo ainda não foi verificado, o Home Assistant pede uma vez um breve relato depois de
três dias de leituras: com um aviso em **Reparos**, que você pode ignorar.

Um nome Bluetooth igual ou uma conexão GATT que funciona não provam compatibilidade de
protocolo. Valores ausentes, pedidos de pareamento repetidos ou um frame diferente também são
um retorno útil.

[Procedimento de teste detalhado](COMPATIBILITY.md) ·
[Desenvolvimento e modelos de relato](CONTRIBUTING.md) ·
[Arquitetura](ARCHITECTURE.md) · [Guia de release](RELEASING.md) ·
[Changelog](../CHANGELOG.md)

## Agradecimentos

Muito obrigado ao **ScooterHacking** pela engenharia reversa, pela
[wiki](https://wiki.scooterhacking.org/doku.php?id=nbdocs) e pelo detalhado
[Ninebot ES Scooter Protocol PDF](https://wiki.scooterhacking.org/lib/exe/fetch.php?media=ninebot_es_scooter_protocol_918.pdf)
(transcrito em [NINEBOT_ES_PROTOCOL.md](NINEBOT_ES_PROTOCOL.md)). Essa documentação é a fonte de
protocolo mais importante do projeto. Os patinetes Xiaomi mais recentes funcionam graças a
[adrisg](https://github.com/adrisg/ha-scooter),
[mehesbalazs](https://github.com/mehesbalazs/xiaomi-scooter-4-pro-2),
[wajo666](https://github.com/wajo666/homeassistant-xiaomi-scooter-elite),
[KuziaMother](https://github.com/KuziaMother/SCOOTER_5_PRO),
[desperado0044](https://github.com/desperado0044/xiaomi-scooter-link) e
[Gadgetbridge](https://gadgetbridge.org/gadgets/scooters/xiaomi/), que publicaram o que descobriram
sobre os próprios patinetes. A origem do código e as licenças de terceiros que se aplicam estão nas
[notas de procedência](THIRD_PARTY.md).

## Agradeça ☕

Passo boa parte do meu tempo livre construindo estes projetos porque gosto de verdade de
transformar novas ideias para o Home Assistant em algo útil e compartilhar com a comunidade.
Muitos dos gadgets de casa inteligente que compro acabam aqui, mais cedo ou mais tarde – de
preferência locais e sem nuvem! Por mais que eu goste, ainda há muito tempo e trabalho por trás
de cada projeto.

Se você gosta de um dos meus projetos ou ele deixa o seu dia a dia um pouco mais fácil, uma
estrela no GitHub ⭐, um retorno ou uma bebida quente para a minha próxima noite em claro
significariam muito para mim. Todo apoio me mantém motivado a tirar mais ideias do papel!

[![PayPal](https://img.shields.io/static/v1?label=Support&message=PayPal&color=0070BA&logo=paypal&logoColor=white&style=for-the-badge)](https://paypal.me/seb5594) [![Buy me a beer](https://raw.githubusercontent.com/seb5594/Home-Assistant-Apps/473dc258f963096745aac327df54950eb9b59066/.github/assets/support-beer.svg)](https://buymeacoffee.com/seb5594)

## Licença

O projeto é publicado sob a [Licença MIT](../LICENSE). Direitos de terceiros sobre material
incorporado continuam valendo; veja a [decisão de licenciamento](LICENSING.md) e as
[notas de procedência](THIRD_PARTY.md).
