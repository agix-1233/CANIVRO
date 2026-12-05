import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Files;
import java.util.Base64;
import java.util.Comparator;
import java.util.TreeSet;

import com.google.gson.stream.JsonWriter;
import com.healthmarketscience.jackcess.DatabaseBuilder;
import com.healthmarketscience.jackcess.Database;
import com.healthmarketscience.jackcess.ColumnBuilder;
import com.healthmarketscience.jackcess.DataType;
import com.healthmarketscience.jackcess.TableBuilder;

public class CanivroAccess {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("Choose one Access file.");

        if (args[0].equals("--self-test")) {
            var folder = Files.createTempDirectory("canivro-mdb-smoke");
            var file = folder.resolve("smoke.mdb");
            try {
                try (var db = DatabaseBuilder.create(Database.FileFormat.V2000, file.toFile())) {
                    new TableBuilder("Smoke").addColumn(new ColumnBuilder("Value", DataType.TEXT))
                        .toTable(db).addRow("Canivro");
                }
                export(file);
            } finally {
                Files.deleteIfExists(file);
                Files.deleteIfExists(folder);
            }
        } else export(Path.of(args[0]));
    }

    private static void export(Path file) throws Exception {
        try (var db = new DatabaseBuilder(file).setReadOnly(true).open();
             var out = new JsonWriter(new OutputStreamWriter(System.out, StandardCharsets.UTF_8))) {
            var names = new TreeSet<String>(Comparator.naturalOrder());
            names.addAll(db.getTableNames());
            out.beginObject();
            for (String name : names) {
                if (db.getTableMetaData(name).isLinked()) continue;
                var table = db.getTable(name);
                out.name(name).beginObject().name("columns").beginArray();
                for (var column : table.getColumns()) out.value(column.getName());
                out.endArray().name("rows").beginArray();
                for (var row : table) {
                    out.beginArray();
                    for (var column : table.getColumns()) {
                        var value = row.get(column.getName());
                        if (value == null) out.nullValue();
                        else if (value instanceof byte[] binary)
                            out.beginObject().name("base64").value(Base64.getEncoder().encodeToString(binary)).endObject();
                        else if (value instanceof Number number) out.value(number);
                        else if (value instanceof Boolean flag) out.value(flag);
                        else out.value(value.toString());
                    }
                    out.endArray();
                }
                out.endArray().endObject();
            }
            out.endObject();
        }
    }
}
