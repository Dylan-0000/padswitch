# padswitch

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/Dylan-0000/padswitch)](../../releases/latest)
![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)

Un interruptor para **mandos USB** en Linux. Apágalo y todo el sistema (juegos, Steam,
el escritorio) deja de ver el mando, como si lo hubieras desenchufado; enciéndelo y vuelve.
Sin tirar del cable ni desvincular controladores a mano.

Funciona con cualquier mando o joystick USB, no con un modelo concreto, y se queda en la
bandeja del sistema para tener el interruptor siempre a un clic.

[Read in English](README.md)

## Características

- Detecta mandos y joysticks USB automáticamente (también detrás de hubs; si tienes varios
  idénticos los distingue por puerto).
- Ventana GTK con un interruptor por mando. **Al cerrar la ventana la app sigue en la
  bandeja del sistema**; desde el menú de la bandeja puedes activar o desactivar cada mando.
- Un mando que apagaste sigue en la lista, para poder volver a encenderlo.
- Línea de comandos para scripts y atajos de teclado: `list`, `on`, `off`, `toggle`, `status`.
- Interfaz en español e inglés (según tu idioma).
- Pequeño y fácil de auditar: solo biblioteca estándar, más GTK del sistema para la interfaz.

## Cómo funciona

Linux permite *desautorizar* un dispositivo USB con
`/sys/bus/usb/devices/<puerto>/authorized`. El kernel lo desmonta (desaparecen sus nodos
`/dev/input/js*` y `event*`) pero lo mantiene enumerado: equivale a desenchufarlo, con la
ventaja de que se puede deshacer. Escribir ese archivo requiere root, así que padswitch lo
hace con un pequeño ayudante privilegiado lanzado con `pkexec`; te pide autenticarte cada vez
que mueves un interruptor.

Los mandos se reconocen por sus capacidades de entrada (los botones `BTN_JOYSTICK` y
`BTN_GAMEPAD`), la misma señal que usan el kernel y SDL para distinguir un mando de un
teclado o un ratón.

## Requisitos

- Linux con polkit (`pkexec`)
- Python 3.9+
- Para la interfaz y la bandeja: PyGObject, GTK 3 y AppIndicator. En Debian/Ubuntu:

  ```bash
  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
  ```

  Sin AppIndicator la interfaz funciona igual, pero al cerrar la ventana la app termina en
  vez de quedarse en la bandeja. En GNOME hace falta además una extensión de bandeja; KDE
  Plasma la trae de serie.

## Descarga

Descarga el paquete para tu sistema desde la **[última versión](../../releases/latest)**
(estos enlaces apuntan siempre a la más reciente):

| Tu sistema | Descarga | Instalación |
|---|---|---|
| Debian, Ubuntu, Linux Mint, Pop!_OS… | [`padswitch_all.deb`](https://github.com/Dylan-0000/padswitch/releases/latest/download/padswitch_all.deb) | `sudo apt install ./padswitch_all.deb` |
| Fedora, openSUSE… | [`padswitch.noarch.rpm`](https://github.com/Dylan-0000/padswitch/releases/latest/download/padswitch.noarch.rpm) | `sudo dnf install ./padswitch.noarch.rpm` |
| Cualquier distro x86_64 | [`padswitch-x86_64.AppImage`](https://github.com/Dylan-0000/padswitch/releases/latest/download/padswitch-x86_64.AppImage) | `chmod +x padswitch-x86_64.AppImage` y luego, una sola vez, `sudo ./padswitch-x86_64.AppImage install` |

Comprueba la descarga con el archivo [`SHA256SUMS`](https://github.com/Dylan-0000/padswitch/releases/latest/download/SHA256SUMS):
`sha256sum -c --ignore-missing SHA256SUMS`.

Notas:

- El **.deb** es la vía mejor probada (es lo que usa el autor). El **.rpm** se genera
  automáticamente y todavía no se ha probado en un Fedora real; avisa si da problemas.
- El **AppImage** es *ligero*: trae padswitch pero usa el Python 3 y GTK 3 de tu sistema, que
  casi todos los escritorios ya tienen. Para cambiar el estado de un mando hace falta un
  ayudante con root, y root no puede leer el montaje de un AppImage, así que
  `sudo ./padswitch-x86_64.AppImage install` copia padswitch a `/usr/local` una sola vez.
  Después puedes ejecutar el AppImage o `padswitch`.
- Cada versión incluye además los archivos *Source code* que genera GitHub.

## Instalar desde el código

```bash
git clone https://github.com/Dylan-0000/padswitch.git
cd padswitch
sudo make install            # instala en /usr/local; usa PREFIX=/usr para cambiarlo
```

Para quitarlo: `sudo make uninstall`. Para probarlo sin instalar: `make run`.

Todo, incluido el ayudante con privilegios, se instala **como root**, de modo que `pkexec`
nunca ejecuta un archivo que puedas modificar.

## Uso

```bash
padswitch                    # abre la ventana (y el icono de la bandeja)
padswitch gui --background   # arranca oculto en la bandeja, p. ej. al iniciar sesión
padswitch list               # muestra los mandos y su estado
padswitch off                # oculta el único mando
padswitch off 054c:0268      # elige por VID:PID, por número de `list` o por nombre
padswitch on  playstation
padswitch toggle
padswitch status             # imprime on/off/unplugged; código 0 solo si está activo
padswitch list --json
```

Para iniciarlo con tu sesión, copia el lanzador y añade `--background`:

```bash
mkdir -p ~/.config/autostart
sed 's|^Exec=.*|Exec=padswitch gui --background|' \
  /usr/local/share/applications/padswitch.desktop > ~/.config/autostart/padswitch.desktop
```

## Modelo de seguridad

Solo `libexec/padswitch-helper` se ejecuta como root, y es deliberadamente estrecho:

- el identificador de bus y el `VID:PID` deben cumplir patrones estrictos, así que nada
  puede salir de `/sys/bus/usb/devices`;
- el `VID:PID` real del dispositivo debe coincidir con el esperado (protege si el mando
  cambió de puerto);
- nunca toca hubs USB;
- **desactivar** solo se permite en dispositivos que ahora mismo parecen mandos, así que el
  ayudante no sirve para apagar un teclado o un disco. **Activar** solo restaura un
  dispositivo.

Por favor, comunica las vulnerabilidades en privado y no en un issue público.

## Limitaciones

- **Solo USB.** Los mandos Bluetooth no están soportados.
- El estado apagado no es persistente: el kernel vuelve a autorizar el dispositivo al
  reconectarlo o reiniciar el equipo.
- Un mando tiene que haberse visto encendido al menos una vez para que se recuerde. Si lo
  apagaste antes de instalar padswitch, vuelve a conectarlo o añade su `VID:PID` a
  `~/.config/padswitch/known.json`.
- Apagar un mando en mitad de una partida lo desconecta igual que tirar del cable.
- Probado en KDE Plasma (Wayland) con un mando compatible con PlayStation 3. Se agradecen
  informes con otros mandos y escritorios.

## Desarrollo

```bash
make test        # tests unitarios, sobre un sysfs falso (nunca tocan tu hardware)
make run         # ejecutar desde el código fuente
```

Estructura: `src/padswitch/devices.py` (detección), `privileged.py` (la parte con root),
`control.py` (envoltorio de pkexec), `cli.py`, `gui.py`, `i18n.py`; los tests están en `tests/`.

## Licencia

[MIT](LICENSE)
