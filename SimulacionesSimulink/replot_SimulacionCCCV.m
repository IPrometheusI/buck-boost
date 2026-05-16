%% replot_SimulacionCCCV.m
% Regenera la figura usando simOut ya en memoria (no re-simula).
% Uso: >> replot_SimulacionCCCV

SD = simOut.ScopeData;
t = SD.time;
V_in = SD.signals(1).values;
V_out = SD.signals(2).values;
I_out = SD.signals(3).values;
duty = SD.signals(4).values;

nBins = 10000;
binEdges = linspace(0, max(t), nBins+1);
binIdx = discretize(t, binEdges);
valid = ~isnan(binIdx);
t2 = accumarray(binIdx(valid), t(valid), [nBins 1], @mean);
Vi = accumarray(binIdx(valid), V_in(valid), [nBins 1], @mean);
Vo = accumarray(binIdx(valid), V_out(valid), [nBins 1], @mean);
Io = accumarray(binIdx(valid), I_out(valid), [nBins 1], @mean);
D  = accumarray(binIdx(valid), duty(valid), [nBins 1], @mean);

fig = figure('Color','w','Position',[100 100 900 700]);

subplot(2,2,1);
plot(t2, Vi, 'b', 'LineWidth', 1);
xlabel('Tiempo (s)','Color','k'); ylabel('V_{in} (V)','Color','k');
title('Voltaje del panel solar','Color','k');
grid on; xlim([0 100]); ylim([0 6]);
set(gca,'Color','w','XColor','k','YColor','k','FontSize',10);

subplot(2,2,2);
plot(t2, Vo, 'r', 'LineWidth', 1);
xlabel('Tiempo (s)','Color','k'); ylabel('V_{out} (V)','Color','k');
title('Voltaje de salida','Color','k');
grid on; xlim([0 100]); ylim([3.5 4]);
set(gca,'Color','w','XColor','k','YColor','k','FontSize',10);

subplot(2,2,3);
plot(t2, Io, 'Color', [0.85 0.33 0.1], 'LineWidth', 1);
xlabel('Tiempo (s)','Color','k'); ylabel('I_{carga} (A)','Color','k');
title('Corriente de carga','Color','k');
grid on; xlim([0 100]); ylim([0 2]);
set(gca,'Color','w','XColor','k','YColor','k','FontSize',10);

subplot(2,2,4);
plot(t2, D, 'Color', [0 0.5 0], 'LineWidth', 1);
xlabel('Tiempo (s)','Color','k'); ylabel('Duty cycle','Color','k');
title('Duty cycle (controlador CC-CV)','Color','k');
grid on; xlim([0 100]); ylim([0 1]);
set(gca,'Color','w','XColor','k','YColor','k','FontSize',10);

sgtitle('Simulacion Buck-Boost No Inversor con Control CC-CV', ...
    'FontSize', 14, 'FontWeight', 'bold', 'Color', 'k');

outFile = fullfile('..','Reporte','Images','SimulacionCCCV.png');
exportgraphics(fig, outFile, 'Resolution', 300);
fprintf('Figura guardada en: %s\n', outFile);
