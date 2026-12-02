# JetAuto simulation

Pacote ROS 2 **Humble / Ubuntu 22.04 / Gazebo Classic 11** para simular somente
o JetAuto. O nome ROS do pacote é `jetauto_simulation`.
Não inicia EKF, navegação, hardware real ou a pilha de voo dos drones.

O robô usa quatro rodas convencionais sem roletes, com juntas contínuas, duas por
lado. O `gazebo_ros2_control/GazeboSystem` fornece as interfaces de velocidade e
os estados das rodas; o `diff_drive_controller` controla os dois lados e calcula
odometria a partir dos encoders simulados. O antigo plugin de movimento planar
foi removido. Raio: **0,049 m**; distância entre centros dos lados: **0,22225 m**.

## Workspace

Os comandos abaixo usam **Bash**. Se seu terminal usa zsh, execute `bash`
antes de segui-los, ou use `setup.zsh` no lugar de `setup.bash` nos comandos
`source`. Carregar `setup.bash` no zsh pode procurar `setup.sh` no diretório
atual e produzir erros de arquivo não encontrado.

```bash
mkdir -p ~/Workspace/src
cd ~/Workspace/src
git clone --branch codex/jetauto-ros2-control-sensors \
  https://github.com/wagnerdgarcia/jetauto_simulation.git
cd ~/Workspace
source /opt/ros/humble/setup.bash
sudo apt update
sudo apt install python3-colcon-common-extensions python3-vcstool python3-rosdep \
  libprotobuf-dev protobuf-compiler libtbb-dev
vcs import --skip-existing --workers 1 --debug src \
  < src/jetauto_simulation/dependencies.repos
# Se ainda não estiver inicializado: sudo rosdep init
rosdep update
# protobuf-dev é o nome usado pelo upstream; libprotobuf-dev foi instalado acima.
rosdep install --from-paths src/jetauto_simulation src/laser_gazebo_resources \
  src/laser_msgs src/laser_uav_simulation --ignore-src --rosdistro humble -y \
  --skip-keys protobuf-dev
CMAKE_BUILD_PARALLEL_LEVEL=2 colcon build --packages-up-to jetauto_simulation \
  --symlink-install --parallel-workers 2
source install/setup.bash
```

Os três repositórios públicos estão fixados por commit em `dependencies.repos`.
Espere o import terminar antes de executar `rosdep`: o aviso de depreciação de
`pkg_resources` não impede os clones. Se o import for interrompido, execute-o
novamente e confirme que os três repositórios têm um HEAD válido. Diretórios
parciais deixados pela interrupção precisam ser inspecionados antes de removê-los.
O `rosdep` acima examina apenas o JetAuto e suas dependências públicas, evitando
erros de pacotes não relacionados que estejam no mesmo workspace.
`laser_gazebo_resources` fornece os plugins e o padrão de varredura Livox;
`laser_msgs` é sua dependência; `laser_uav_simulation` fornece as malhas dos sensores
e os exemplos usados como referência. A pilha de voo não é iniciada.

Neste ambiente cloud, `~/Workspace` aponta para `/workspace/Workspace`, e
`src/jetauto_simulation` aponta para o checkout editável `/workspace/jetauto_simulation`.
O host é Debian; ROS roda em um container Ubuntu. Não instale os pacotes Humble
diretamente no Debian. A instalação completa do container depende de liberar
`packages.ros.org` nas configurações de rede do ambiente.

## Mundo aberto: spawn do robô

Abra primeiro seu mundo, mantendo o mesmo `ROS_DOMAIN_ID` e `GAZEBO_MASTER_URI`
nos terminais dos dois processos:

```bash
source ~/Workspace/install/setup.bash
ros2 launch laser_rahcm_simulation world.launch.py world:=mangrove.world gui:=true load_usv:=false
```

Em outro terminal, ajuste a posição para uma região de terreno do seu mundo:

```bash
source ~/Workspace/install/setup.bash
ros2 launch jetauto_simulation spawn.launch.py x:=0.0 y:=0.0 z:=0.1 yaw:=0.0
```

O spawner espera o serviço do Gazebo, insere `jetauto`, ativa
`joint_state_broadcaster` e depois `diff_drive_controller`. Não existe um segundo
`ros2_control_node`, nem um `joint_state_publisher` com posições artificiais.
Uma falha de spawn ou ativação encerra o launch com o motivo registrado.
Execute uma instância do robô por servidor Gazebo; o namespace é `/jetauto`.

## Mangrove em um comando

Com o overlay privado que contém `laser_rahcm_simulation` instalado e carregado:

```bash
ros2 launch jetauto_simulation mangrove.launch.py gui:=true load_usv:=false \
  x:=0.0 y:=0.0 z:=0.1 yaw:=0.0
```

Esse launch chama exatamente `laser_rahcm_simulation/world.launch.py` com
`world:=mangrove.world`, `gui` e `load_usv`, e depois usa o mesmo fluxo de spawn.
Por padrão, `load_usv:=false` deixa apenas o JetAuto; use `load_usv:=true`
para carregar também o USV do mundo privado. O pacote privado e
seu mundo **não estão incluídos** nos repositórios públicos. A posição acima é
um exemplo, não uma posição de terreno verificada no mangrove. O launch não
substitui silenciosamente o mundo quando o overlay privado está ausente.

Para qualquer arquivo de mundo acessível localmente:

```bash
ros2 launch jetauto_simulation simulation_world.launch.py \
  world:=/caminho/absoluto/meu_mundo.world gui:=true
```

Sem `world:=`, abre um mundo pequeno local com chão e uma parede para verificar
movimento e sensores. O antigo `worlds/arena_1.world` continua disponível como
exemplo, mas não inicia por padrão. `gui:=false` desativa o cliente Gazebo;
as câmeras ainda precisam de um contexto de renderização no servidor. Em uma
máquina sem display, use Xvfb e renderização por software, por exemplo:

```bash
LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a ros2 launch jetauto_simulation \
  simulation_world.launch.py gui:=false
```

## Controle e odometria

```bash
ros2 control list_controllers -c /jetauto/controller_manager
ros2 control list_hardware_interfaces -c /jetauto/controller_manager
ros2 topic pub --rate 10 /jetauto/diff_drive_controller/cmd_vel_unstamped \
  geometry_msgs/msg/Twist '{linear: {x: 0.2}, angular: {z: 0.0}}'
```

Publique continuamente enquanto deseja mover. O controlador freia se ficar
0,5 s sem comandos. Para parar explicitamente:

```bash
ros2 topic pub --once /jetauto/diff_drive_controller/cmd_vel_unstamped \
  geometry_msgs/msg/Twist '{linear: {x: 0.0}, angular: {z: 0.0}}'
```

O comando é `geometry_msgs/msg/Twist`, pois `use_stamped_vel: false`. A odometria
sai em `/jetauto/diff_drive_controller/odom`. O controlador publica
`odom -> jetauto/base_footprint`; o `robot_state_publisher` publica os demais
frames com prefixo `jetauto/`. Não há EKF ou outra fonte concorrente desse TF.
Rodas convencionais não permitem velocidade lateral `linear.y`.

## Sensores

| Sensor | Tópicos principais | Plugin |
| --- | --- | --- |
| LiDAR 2D original | `/jetauto/lidar/scan` | `libgazebo_ros_ray_sensor.so` |
| IMU original | `/jetauto/imu/data` | `libgazebo_ros_imu_sensor.so` |
| Livox MID-360 | `/jetauto/livox/lidar`, `/jetauto/livox/imu/data` | `libLivoxPluginGazebo.so`, `libImuPluginGazebo.so` |
| D435i | `/jetauto/d435i/color/image_raw`, `/jetauto/d435i/infra1/image_raw`, `/jetauto/d435i/infra2/image_raw`, `/jetauto/d435i/aligned_depth_to_color/image_raw`, `/jetauto/d435i/lidar`, `/jetauto/d435i/imu/data` | `libRealsensePluginGazebo.so`, `libImuPluginGazebo.so` |

A D435i publica também `camera_info` para as imagens. O depth é `16UC1` em
milímetros e a nuvem é `PointCloud2`. O MID-360 usa o CSV
`mid360-real-centr.csv` e `publish_pointcloud_type=2` (nuvem com campos Livox),
com 20.000 amostras e stride 10 por atualização a 10 Hz. A câmera usa resolução
640×360 e 30 Hz para limitar o custo de renderização. Ambos têm IMU separada
simulada a 200 Hz. São modelos de simulação, não drivers de hardware.

Os plugins LASER publicam seus TFs internos; os links URDF `livox_mount` e
`d435i_mount` não duplicam esses frames. Os offsets ópticos e a baseline estéreo
seguem o plugin RealSense. Os argumentos de montagem atualizam tanto a pose
física como os TFs publicados pelos plugins:

```bash
ros2 launch jetauto_simulation spawn.launch.py \
  enable_lidar:=true enable_livox:=true enable_realsense:=true \
  livox_xyz:='0.025 0 0.28' livox_rpy:='0 0 0' \
  realsense_xyz:='0.15 0 0.20' realsense_rpy:='0 0 0'
```

`enable_lidar`, `enable_livox` e `enable_realsense` podem ser `false`, inclusive
para isolar falhas de renderização. `controllers_file:=/caminho/controllers.yaml`
permite outra configuração de controle. Os mesmos argumentos podem ser usados
nos launches `simulation_world.launch.py` e `mangrove.launch.py`.

## Validação

```bash
colcon test --packages-select jetauto_simulation --event-handlers console_direct+
colcon test-result --verbose
ros2 launch jetauto_simulation rviz.launch.py
```

Os testes de modelo verificam eixos/rodas, interfaces de controle, dimensões do
controlador, nomes de sensores, baseline, montagem, malhas e as oito combinações
de sensores opcionais. Eles não substituem o teste com Gazebo:

1. Confirme os dois controllers no estado `active` e as quatro interfaces de
   velocidade como `claimed`.
2. Receba `/clock`, a odometria, ambas as IMUs e as nuvens/imagens. Confira também
   `/jetauto/joint_states` e a árvore TF.
3. Comande avanço e rotação; confirme movimento físico e odometria, e depois
   publique velocidade zero. No mundo local, a parede a 3 m permite conferir
   retornos válidos dos sensores.

Referências dos sensores:
[LASER Gazebo Resources](https://github.com/LASER-Robotics/laser_gazebo_resources)
e [exemplos UAV](https://github.com/LASER-Robotics/laser_uav_simulation).
