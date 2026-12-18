package claude.knimerunner;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

import org.eclipse.equinox.app.IApplication;
import org.eclipse.equinox.app.IApplicationContext;
import org.knime.core.data.*;
import org.knime.core.node.*;
import org.knime.core.node.config.base.AbstractConfigEntry;
import org.knime.core.node.extension.NodeFactoryProvider;
import org.knime.core.node.port.PortObject;
import org.knime.core.node.workflow.*;
import org.knime.core.node.workflow.contextv2.WorkflowContextV2;

/**
 * Headless KNIME runner.
 *   -workflow=<dir>  run an existing (extracted) workflow
 *   -spec=<file>     build a workflow from a spec file, then run it
 *   -out=<dir>       where CSV outputs / status / settings dumps are written
 *   -save=<dir>      (spec mode) save the built + executed workflow there
 * Spec lines (tab separated):
 *   NODE  key  factoryClass
 *   SET   key  path/to/entry  string|int|double|bool|long  value
 *   ARRAY key  path/to/array  v1  v2 ...          (string array; no values = empty array)
 *   CONN  srcKey  srcPort  dstKey  dstPort        (ports numbered like KNIME: first data port = 1)
 *   DUMP  key                                     (write the node's full settings XML to out dir)
 */
public class RunApp implements IApplication {

    private File out;

    @Override
    public Object start(final IApplicationContext context) throws Exception {
        String[] args = (String[])context.getArguments().get(IApplicationContext.APPLICATION_ARGS);
        String wf = null, spec = null, outDir = "knime_out", save = null;
        for (String a : args) {
            if (a.startsWith("-workflow=")) wf = a.substring(10);
            else if (a.startsWith("-spec=")) spec = a.substring(6);
            else if (a.startsWith("-out=")) outDir = a.substring(5);
            else if (a.startsWith("-save=")) save = a.substring(6);
        }
        out = new File(outDir);
        out.mkdirs();
        WorkflowManager wfm;
        Map<String, NodeID> keys = new LinkedHashMap<>();
        if (wf != null) {
            File dir = new File(wf);
            WorkflowLoadHelper lh = new WorkflowLoadHelper(dir);
            WorkflowPersistor.WorkflowLoadResult lr = WorkflowManager.loadProject(dir, new ExecutionMonitor(), lh);
            log("LOAD " + lr.getType() + " " + lr.getMessage().replace('\n', ' '));
            wfm = lr.getWorkflowManager();
            wfm.resetAndConfigureAll();
        } else {
            Path tmp = Files.createTempDirectory("kspec");
            Path wfdir = tmp.resolve("Quiz_Workflow");
            Files.createDirectories(wfdir);
            WorkflowContextV2 ctx = WorkflowContextV2.forTemporaryWorkflow(wfdir, null);
            wfm = WorkflowManager.ROOT.createAndAddProject("Quiz_Workflow", new WorkflowCreationHelper(ctx));
            buildFromSpec(wfm, new File(spec), keys);
        }
        boolean ok = wfm.executeAllAndWaitUntilDone();
        log("EXECUTED all_ok=" + ok);
        dump(wfm, "");
        if (save != null) {
            File sd = new File(save);
            sd.mkdirs();
            wfm.save(sd, new ExecutionMonitor(), true);
            log("SAVED " + sd);
        }
        try { WorkflowManager.ROOT.removeProject(wfm.getID()); } catch (Exception e) { /* ignore */ }
        return IApplication.EXIT_OK;
    }

    private void buildFromSpec(final WorkflowManager wfm, final File spec, final Map<String, NodeID> keys) throws Exception {
        List<String[]> lines = new ArrayList<>();
        for (String l : Files.readAllLines(spec.toPath(), StandardCharsets.UTF_8)) {
            if (l.isBlank() || l.startsWith("#")) continue;
            lines.add(l.split("\t", -1));
        }
        Map<String, NodeSettings> pending = new LinkedHashMap<>();
        for (String[] t : lines) {
            switch (t[0]) {
                case "NODE": {
                    Optional<NodeFactory<NodeModel>> f = NodeFactoryProvider.getInstance().getNodeFactory(t[2]);
                    if (f.isEmpty()) throw new IllegalArgumentException("Unknown node factory " + t[2]);
                    NodeID id = wfm.createAndAddNode(f.get());
                    keys.put(t[1], id);
                    NodeSettings s = new NodeSettings("settings");
                    wfm.saveNodeSettings(id, s);
                    pending.put(t[1], s);
                    log("NODE " + t[1] + " -> " + id + " " + wfm.getNodeContainer(id).getName());
                    break;
                }
                case "SET": {
                    NodeSettings s = pending.get(t[1]);
                    String[] path = t[2].split("/");
                    ConfigNav nav = navigate(s, path);
                    String k = path[path.length - 1];
                    switch (t[3]) {
                        case "string": nav.cfg.addString(k, t[4]); break;
                        case "int": nav.cfg.addInt(k, Integer.parseInt(t[4])); break;
                        case "long": nav.cfg.addLong(k, Long.parseLong(t[4])); break;
                        case "double": nav.cfg.addDouble(k, Double.parseDouble(t[4])); break;
                        case "bool": nav.cfg.addBoolean(k, Boolean.parseBoolean(t[4])); break;
                        case "null": nav.cfg.addString(k, null); break;
                        default: throw new IllegalArgumentException("type " + t[3]);
                    }
                    break;
                }
                case "ARRAY": {
                    NodeSettings s = pending.get(t[1]);
                    String[] path = t[2].split("/");
                    ConfigNav nav = navigate(s, path);
                    String[] vals = Arrays.copyOfRange(t, 3, t.length);
                    if (vals.length == 1 && vals[0].isEmpty()) vals = new String[0];
                    nav.cfg.addStringArray(path[path.length - 1], vals);
                    break;
                }
                case "CONN": {
                    applyPending(wfm, keys, pending);
                    wfm.addConnection(keys.get(t[1]), Integer.parseInt(t[2]), keys.get(t[3]), Integer.parseInt(t[4]));
                    break;
                }
                case "DUMP": {
                    NodeSettings s = pending.containsKey(t[1]) ? pending.get(t[1]) : null;
                    if (s == null) { s = new NodeSettings("settings"); wfm.saveNodeSettings(keys.get(t[1]), s); }
                    try (OutputStream os = new FileOutputStream(new File(out, "settings_" + t[1] + ".xml"))) { s.saveToXML(os); }
                    break;
                }
                default: throw new IllegalArgumentException("Bad spec line: " + String.join(" ", t));
            }
        }
        applyPending(wfm, keys, pending);
    }

    private void applyPending(final WorkflowManager wfm, final Map<String, NodeID> keys, final Map<String, NodeSettings> pending) {
        for (Map.Entry<String, NodeSettings> e : pending.entrySet()) {
            try {
                wfm.loadNodeSettings(keys.get(e.getKey()), e.getValue());
            } catch (Exception ex) {
                log("SETTINGS-ERROR " + e.getKey() + ": " + ex.getMessage());
            }
        }
        pending.clear();
    }

    private static class ConfigNav { NodeSettings cfg; }

    private ConfigNav navigate(final NodeSettings root, final String[] path) throws InvalidSettingsException {
        NodeSettings cur = root;
        for (int i = 0; i < path.length - 1; i++) {
            if (cur.containsKey(path[i])) {
                cur = cur.getNodeSettings(path[i]);
            } else {
                cur = (NodeSettings)cur.addNodeSettings(path[i]);
            }
        }
        ConfigNav n = new ConfigNav();
        n.cfg = cur;
        return n;
    }

    private void dump(final WorkflowManager wfm, final String prefix) throws IOException {
        for (NodeContainer nc : wfm.getNodeContainers()) {
            String id = nc.getID().toString();
            String safe = prefix + nc.getNameWithID().replaceAll("[^A-Za-z0-9#()_ .+-]", "_");
            NodeMessage m = nc.getNodeMessage();
            log("NODE-STATE " + nc.getNameWithID() + " | " + nc.getNodeContainerState()
                + (m != null && m.getMessageType() != NodeMessage.Type.RESET ? " | " + m.getMessageType() + ": " + m.getMessage().replace('\n', ' ') : ""));
            int start = (nc instanceof WorkflowManager) ? 0 : 1;
            for (int p = start; p < nc.getNrOutPorts(); p++) {
                int userPort = (nc instanceof WorkflowManager) ? p + 1 : p;
                PortObject po = nc.getOutPort(p).getPortObject();
                if (po == null) continue;
                if (po instanceof BufferedDataTable) {
                    writeCsv((BufferedDataTable)po, new File(out, safe + " port" + userPort + ".csv"));
                } else {
                    try (Writer w = new OutputStreamWriter(new FileOutputStream(new File(out, safe + " port" + userPort + ".txt")), StandardCharsets.UTF_8)) {
                        w.write(po.getClass().getName() + "\n" + po.getSummary() + "\n");
                        try { w.write(String.valueOf(nc.getOutPort(p).getPortObjectSpec())); } catch (Exception e) { /* */ }
                    }
                }
            }
            if (nc instanceof SubNodeContainer) {
                dump(((SubNodeContainer)nc).getWorkflowManager(), safe + " - ");
            } else if (nc instanceof WorkflowManager) {
                dump((WorkflowManager)nc, safe + " - ");
            }
        }
    }

    private static String q(final String s) {
        if (s == null) return "";
        if (s.contains(",") || s.contains("\"") || s.contains("\n")) return "\"" + s.replace("\"", "\"\"") + "\"";
        return s;
    }

    private void writeCsv(final BufferedDataTable t, final File f) throws IOException {
        DataTableSpec spec = t.getDataTableSpec();
        try (Writer w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(f), StandardCharsets.UTF_8))) {
            StringBuilder h = new StringBuilder("RowID");
            for (DataColumnSpec c : spec) h.append(',').append(q(c.getName()));
            w.write(h.append('\n').toString());
            StringBuilder ty = new StringBuilder("#type");
            for (DataColumnSpec c : spec) ty.append(',').append(q(c.getType().toPrettyString()));
            w.write(ty.append('\n').toString());
            try (var it = t.iterator()) {
                while (it.hasNext()) {
                    DataRow r = it.next();
                    StringBuilder sb = new StringBuilder(q(r.getKey().getString()));
                    for (DataCell c : r) sb.append(',').append(c.isMissing() ? "?" : q(c.toString()));
                    w.write(sb.append('\n').toString());
                }
            }
        }
    }

    private void log(final String s) {
        System.out.println("[runner] " + s);
        try (Writer w = new OutputStreamWriter(new FileOutputStream(new File(out, "status.txt"), true), StandardCharsets.UTF_8)) {
            w.write(s + "\n");
        } catch (IOException e) { /* ignore */ }
    }

    @Override
    public void stop() { }
}
