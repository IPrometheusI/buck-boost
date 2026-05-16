%% plot_SimulacionCCCV.m
% Corre la simulacion NonInv_BuckBoost y genera SimulacionCCCV.png
% con fondo blanco y texto negro (formato para paper IEEE).
%
% Uso: abrir MATLAB en esta carpeta y ejecutar:
%   >> plot_SimulacionCCCV

%% Cargar datos del panel y correr simulacion
model = 'NonInv_BuckBoost';
load('panel_data.mat');
open_system(model);
fprintf('Corriendo simulacion (%ss, ode23t)... puede tardar ~7 min\n', ...
    get_param(model, 'StopTime'));
simOut = sim(model);
fprintf('Simulacion completada.\n');

%% Extraer senales del Scope
SD = simOut.ScopeData;
t    = SD.time;
V_in = SD.signals(1).values;
V_out= SD.signals(2).values;
I_out= SD.signals(3).values;
duty = SD.signals(4).values;

% Suavizar corriente con promedio movil (1 ciclo PWM = 33us)
% para capturar el valor medio sin aliasing del rizado 30kHz
dt_avg = median(diff(t));
winSize = max(1, round(1/(30e3 * dt_avg)));
I_avg = movmean(I_out, winSize);

% Reducir puntos para que el plot sea manejable (~10k puntos)
N   = max(1, floor(length(t) / 10000));
idx = 1:N:length(t);
t    = t(idx);
V_in = V_in(idx);
V_out= V_out(idx);
I_out= I_avg(idx);
duty = duty(idx);

%% Crear figura 2x2
fig = figure('Color','w', 'Position',[100 100 900 700]);

% --- V_in ---
subplot(2,2,1);
plot(t, V_in, 'b', 'LineWidth', 1);
xlabel('Tiempo (s)', 'Color', 'k'); ylabel('V_{in} (V)', 'Color', 'k');
title('Voltaje del panel solar', 'Color', 'k');
grid on; xlim([0 100]); ylim([0 6]);

% --- V_out ---
subplot(2,2,2);
plot(t, V_out, 'r', 'LineWidth', 1);
xlabel('Tiempo (s)', 'Color', 'k'); ylabel('V_{out} (V)', 'Color', 'k');
title('Voltaje de salida', 'Color', 'k');
grid on; xlim([0 100]); ylim([3.5 4.3]);

% --- I_carga ---
subplot(2,2,3);
plot(t, I_out, 'Color', [0.85 0.33 0.1], 'LineWidth', 0.5);
xlabel('Tiempo (s)', 'Color', 'k'); ylabel('I_{carga} (A)', 'Color', 'k');
title('Corriente de carga', 'Color', 'k');
grid on; xlim([0 100]); ylim([0 3]);

% --- Duty cycle ---
subplot(2,2,4);
plot(t, duty, 'Color', [0 0.5 0], 'LineWidth', 1);
xlabel('Tiempo (s)', 'Color', 'k'); ylabel('Duty cycle', 'Color', 'k');
title('Duty cycle (controlador CC-CV)', 'Color', 'k');
grid on; xlim([0 100]); ylim([0 1]);

% Titulo general
sgtitle('Simulacion Buck-Boost No Inversor con Control CC-CV', ...
    'FontSize', 14, 'FontWeight', 'bold', 'Color', 'k');

% Formato global: fondo blanco, texto negro
axs = findall(fig, 'Type', 'axes');
set(axs, 'Color', 'w', 'XColor', 'k', 'YColor', 'k', 'FontSize', 10);

%% Guardar PNG a 300 DPI
outFile = fullfile('..','Reporte','Images','SimulacionCCCV.png');
exportgraphics(fig, outFile, 'Resolution', 300);
fprintf('Figura guardada en: %s\n', outFile);
