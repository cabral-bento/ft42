BEGIN TRANSACTION;
CREATE TABLE attempts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    exercise    TEXT    NOT NULL,
    passed      INTEGER NOT NULL,
    seconds     REAL    NOT NULL DEFAULT 0,
    at          REAL    NOT NULL,
    detail      TEXT    NOT NULL DEFAULT ''
);
INSERT INTO "attempts" VALUES(1,'shell/001',1,42.5,1772442300.0,'');
INSERT INTO "attempts" VALUES(2,'shell/002',1,42.5,1772442600.0,'');
INSERT INTO "attempts" VALUES(3,'shell/003',1,42.5,1772442900.0,'');
INSERT INTO "attempts" VALUES(4,'shell/004',0,42.5,1772443200.0,'');
INSERT INTO "attempts" VALUES(5,'shell/004',0,42.5,1772443500.0,'');
INSERT INTO "attempts" VALUES(6,'shell/004',1,42.5,1772443800.0,'');
INSERT INTO "attempts" VALUES(7,'shell/005',0,42.5,1772444100.0,'');
INSERT INTO "attempts" VALUES(8,'shell/005',0,42.5,1772444400.0,'');
INSERT INTO "attempts" VALUES(9,'shell/005',0,42.5,1772444700.0,'');
INSERT INTO "attempts" VALUES(10,'shell/006',0,42.5,1772445000.0,'');
INSERT INTO "attempts" VALUES(11,'shell/006',0,42.5,1772445300.0,'');
INSERT INTO "attempts" VALUES(12,'shell/006',0,42.5,1772445600.0,'');
INSERT INTO "attempts" VALUES(13,'shell/006',1,42.5,1772445900.0,'');
INSERT INTO "attempts" VALUES(14,'make/001',1,42.5,1772633100.0,'');
INSERT INTO "attempts" VALUES(15,'make/002',1,42.5,1772633400.0,'');
INSERT INTO "attempts" VALUES(16,'make/003',0,42.5,1772633700.0,'');
INSERT INTO "attempts" VALUES(17,'make/003',0,42.5,1772634000.0,'');
INSERT INTO "attempts" VALUES(18,'python/001',1,42.5,1772705100.0,'');
INSERT INTO "attempts" VALUES(19,'python/002',1,42.5,1772705400.0,'');
INSERT INTO "attempts" VALUES(20,'python/003',0,42.5,1772705700.0,'');
INSERT INTO "attempts" VALUES(21,'exame/011-ft_putchar',0,42.5,1772813100.0,'');
INSERT INTO "attempts" VALUES(22,'exame/011-ft_putchar',1,42.5,1772813400.0,'');
INSERT INTO "attempts" VALUES(23,'exame/020-first_word',0,42.5,1772813700.0,'');
INSERT INTO "attempts" VALUES(24,'exame/020-first_word',1,42.5,1772993100.0,'');
INSERT INTO "attempts" VALUES(25,'exame/020-ft_strlen',1,42.5,1773165900.0,'');
INSERT INTO "attempts" VALUES(26,'exame/021-ft_strcmp',1,42.5,1773166200.0,'');
INSERT INTO "attempts" VALUES(27,'exame/022-hidenp',0,42.5,1773166500.0,'');
CREATE TABLE declared (
    concept     TEXT PRIMARY KEY,
    at          REAL NOT NULL
);
INSERT INTO "declared" VALUES('ajuda',1772442000.0);
INSERT INTO "declared" VALUES('array',1772442000.0);
INSERT INTO "declared" VALUES('caminhos',1772442000.0);
INSERT INTO "declared" VALUES('ciclo',1772442000.0);
INSERT INTO "declared" VALUES('compilar',1772442000.0);
INSERT INTO "declared" VALUES('condicao',1772442000.0);
INSERT INTO "declared" VALUES('criar-apagar',1772442000.0);
INSERT INTO "declared" VALUES('depurar',1772442000.0);
INSERT INTO "declared" VALUES('editor',1772442000.0);
INSERT INTO "declared" VALUES('escopo',1772442000.0);
INSERT INTO "declared" VALUES('funcao',1772442000.0);
INSERT INTO "declared" VALUES('leak',1772442000.0);
INSERT INTO "declared" VALUES('main',1772442000.0);
INSERT INTO "declared" VALUES('malloc',1772442000.0);
INSERT INTO "declared" VALUES('navegar',1772442000.0);
INSERT INTO "declared" VALUES('operadores',1772442000.0);
INSERT INTO "declared" VALUES('ponteiro',1772442000.0);
INSERT INTO "declared" VALUES('recursao',1772442000.0);
INSERT INTO "declared" VALUES('stack-heap',1772442000.0);
INSERT INTO "declared" VALUES('terminal',1772442000.0);
INSERT INTO "declared" VALUES('tipos',1772442000.0);
CREATE TABLE revealed (
    exercise    TEXT PRIMARY KEY,
    at          REAL NOT NULL
);
INSERT INTO "revealed" VALUES('shell/005',1772444700.0);
INSERT INTO "revealed" VALUES('shell/006',1772445600.0);
CREATE INDEX idx_attempts_exercise ON attempts(exercise);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('attempts',27);
COMMIT;
