BEGIN TRANSACTION;
CREATE TABLE attempts (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        exercise    TEXT    NOT NULL,
        passed      INTEGER NOT NULL,
        seconds     REAL    NOT NULL DEFAULT 0,
        at          REAL    NOT NULL,
        detail      TEXT    NOT NULL DEFAULT ''
    , origin TEXT, help INTEGER);
INSERT INTO "attempts" VALUES(1,'shell/001',1,42.5,1795242600.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(2,'shell/002',0,42.5,1795286100.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(3,'shell/002',1,42.5,1795286400.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(4,'shell/003',0,42.5,1795329900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(5,'shell/003',0,42.5,1795330200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(6,'shell/003',1,42.5,1795330500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(7,'shell/013',1,42.5,1795374000.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(8,'shell/035',0,42.5,1795417500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(9,'shell/035',1,42.5,1795417800.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(10,'shell/036',0,42.5,1795461300.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(11,'shell/036',0,42.5,1795461600.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(12,'shell/036',1,42.5,1795461900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(13,'shell/037',1,42.5,1795505400.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(14,'shell/038',0,42.5,1795548900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(15,'shell/038',1,42.5,1795549200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(16,'shell/121',0,42.5,1795592700.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(17,'shell/121',0,42.5,1795593000.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(18,'shell/121',1,42.5,1795593300.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(19,'shell/141',1,42.5,1795636800.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(20,'make/001',0,42.5,1795680300.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(21,'make/001',1,42.5,1795680600.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(22,'make/002',0,42.5,1795724100.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(23,'make/002',0,42.5,1795724400.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(24,'make/002',1,42.5,1795724700.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(25,'make/068',1,42.5,1795768200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(26,'make/074',0,42.5,1795811700.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(27,'make/074',1,42.5,1795812000.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(28,'make/109',0,42.5,1795855500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(29,'make/109',0,42.5,1795855800.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(30,'make/109',1,42.5,1795856100.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(31,'python/001',1,42.5,1795899600.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(32,'python/002',0,42.5,1795943100.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(33,'python/002',1,42.5,1795943400.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(34,'python/004',0,42.5,1795986900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(35,'python/004',0,42.5,1795987200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(36,'python/004',1,42.5,1795987500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(37,'python/005',1,42.5,1796031000.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(38,'python/006',0,42.5,1796074500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(39,'python/006',1,42.5,1796074800.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(40,'python/007',0,42.5,1796118300.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(41,'python/007',0,42.5,1796118600.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(42,'python/007',1,42.5,1796118900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(43,'python/008',1,42.5,1796162400.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(44,'python/009',0,42.5,1796205900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(45,'python/009',1,42.5,1796206200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(46,'exame/011-ft_putchar',0,42.5,1796249700.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(47,'exame/011-ft_putchar',0,42.5,1796250000.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(48,'exame/011-ft_putchar',1,42.5,1796250300.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(49,'exame/011-is_negative',1,42.5,1796293800.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(50,'exame/011-first_last',0,42.5,1796337300.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(51,'exame/011-first_last',1,42.5,1796337600.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(52,'exame/011-repeat_char',0,42.5,1796381100.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(53,'exame/011-repeat_char',0,42.5,1796381400.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(54,'exame/011-repeat_char',1,42.5,1796381700.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(55,'exame/012-abs_value',1,42.5,1796425200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(56,'exame/014-reverse_array',0,42.5,1796468700.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(57,'exame/014-reverse_array',1,42.5,1796469000.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(58,'exame/019-mul_cabe',0,42.5,1796512500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(59,'exame/019-mul_cabe',0,42.5,1796512800.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(60,'exame/019-mul_cabe',1,42.5,1796513100.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(61,'exame/020-first_word',1,42.5,1796556600.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(62,'exame/020-ft_strcpy',0,42.5,1796600100.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(63,'exame/020-ft_strcpy',1,42.5,1796600400.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(64,'exame/021-ft_atoi',0,42.5,1796643900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(65,'exame/021-ft_atoi',0,42.5,1796644200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(66,'exame/021-ft_atoi',1,42.5,1796644500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(67,'exame/022-lcm',1,42.5,1796688000.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(68,'exame/023-ft_split',0,42.5,1796731500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(69,'exame/023-ft_split',1,42.5,1796731800.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(70,'exame/031-filter',0,42.5,1796775300.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(71,'exame/031-filter',0,42.5,1796775600.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(72,'exame/031-filter',1,42.5,1796775900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(73,'exame/032-tsp',1,42.5,1796819400.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(74,'exame/042-vbc',0,42.5,1796862900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(75,'exame/042-vbc',1,42.5,1796863200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(76,'make/080',0,42.5,1796863500.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(77,'exame/020-ft_strlen',1,42.5,1797789900.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(78,'exame/021-ft_strcmp',1,42.5,1797790200.0,'',NULL,NULL);
INSERT INTO "attempts" VALUES(79,'exame/022-hidenp',0,42.5,1797790500.0,'',NULL,NULL);
CREATE TABLE avaliacoes (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        project     TEXT    NOT NULL,
        passed      INTEGER NOT NULL,
        at          REAL    NOT NULL,
        detail      TEXT    NOT NULL DEFAULT ''
    );
CREATE TABLE declared (
        concept     TEXT PRIMARY KEY,
        at          REAL NOT NULL
    );
CREATE TABLE fases (
        track       TEXT NOT NULL,
        phase       TEXT NOT NULL,
        at          REAL NOT NULL,
        how         TEXT NOT NULL DEFAULT '',
        PRIMARY KEY (track, phase)
    );
CREATE TABLE hints (
    exercise    TEXT PRIMARY KEY,
    level       INTEGER NOT NULL,
    at          REAL NOT NULL
);
CREATE TABLE revealed (
        exercise    TEXT PRIMARY KEY,
        at          REAL NOT NULL
    , last_at REAL);
CREATE INDEX idx_attempts_exercise ON attempts(exercise);
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('attempts',79);
COMMIT;
