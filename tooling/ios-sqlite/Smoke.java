import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.*;
import java.util.stream.Stream;

class Smoke {
    static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
    }
    static String scalar(Statement s, String query) throws SQLException {
        try (ResultSet row = s.executeQuery(query)) {
            check(row.next(), "missing result: " + query);
            return row.getString(1);
        }
    }
    public static void main(String[] args) throws Exception {
        Path tmp = Path.of(System.getProperty("org.sqlite.tmpdir"));
        Path db = Files.createTempDirectory("air-marketguard-smoke-").resolve("encounters.db");
        String url = "jdbc:sqlite:" + db.toAbsolutePath();
        Class.forName("org.sqlite.JDBC");
        try (Connection c = DriverManager.getConnection(url); Statement s = c.createStatement()) {
            check("3.53.4".equals(scalar(s, "SELECT sqlite_version()")), "wrong SQLite version");
            check("1".equals(scalar(s, "SELECT sqlite_compileoption_used('OMIT_LOAD_EXTENSION')")), "did not load Air adapter");
            check("1".equals(scalar(s, "SELECT sqlite_compileoption_used('JDBC_EXTENSIONS')")), "built-ins lost");
            check("wal".equals(scalar(s, "PRAGMA journal_mode=WAL")), "WAL unavailable");
            s.executeUpdate("CREATE TABLE encounters(uuid TEXT PRIMARY KEY, seen INT NOT NULL, player TEXT)");
            for (int i=0; i<2; ++i) {
                try (PreparedStatement p = c.prepareStatement("INSERT INTO encounters VALUES (?, ?, ?) ON CONFLICT(uuid) DO UPDATE SET seen=seen+1")) {
                    p.setString(1, "00000000-0000-0000-0000-000000000001");
                    p.setInt(2, 1);
                    p.setString(3, "test-İ");
                    check(p.executeUpdate() == 1, "insert/upsert");
                }
            }
            check("ok".equals(scalar(s, "PRAGMA integrity_check")), "db integrity");
            check("3".equals(scalar(s, "SELECT abs(-3)")), "ordinary SQL broken");
            try {
                s.executeQuery("SELECT load_extension('must-not-load')");
                throw new AssertionError("gave SQL access to dynamic loading");
            } catch (SQLException expected) {
                check(expected.getMessage().contains("no such function"), "unexpected load_extension error: " + expected);
            }
        }
        try (Connection c = DriverManager.getConnection(url); Statement s = c.createStatement()) {
            check("2".equals(scalar(s, "SELECT seen FROM encounters")), "count lost on reopen");
            check("test-İ".equals(scalar(s, "SELECT player FROM encounters")), "name lost on reopen");
        }
        try (Stream<Path> files = Files.list(tmp)) {
            check(files.noneMatch(p -> p.getFileName().toString().startsWith("sqlite-")), "driver extracted native code into tmp");
        }
        Files.delete(db);
        Files.delete(db.getParent());
        System.out.println("PASS: xerial 3.53.4.0 selected our JNI library without extraction; SQLite 3.53.4 WAL, prepare, upsert, UTF-8, reopen, integrity and disabled SQL extensions");
    }
}
