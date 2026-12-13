PRAGMA foreign_keys=ON;
CREATE TABLE regions(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL);
CREATE TABLE species(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL,type TEXT NOT NULL,rarity TEXT NOT NULL,health INTEGER NOT NULL CHECK(health>0),attack INTEGER NOT NULL CHECK(attack>0),defense INTEGER NOT NULL CHECK(defense>=0),speed INTEGER NOT NULL CHECK(speed>0),portrait TEXT NOT NULL);
CREATE TABLE monsters(id INTEGER PRIMARY KEY,species_id INTEGER NOT NULL REFERENCES species,nickname TEXT UNIQUE NOT NULL,health INTEGER NOT NULL CHECK(health>0));
CREATE TABLE observations(id INTEGER PRIMARY KEY,species_id INTEGER NOT NULL REFERENCES species,region_id INTEGER NOT NULL REFERENCES regions,note TEXT);
CREATE TABLE expeditions(id INTEGER PRIMARY KEY,name TEXT NOT NULL,region_id INTEGER NOT NULL REFERENCES regions);
CREATE TABLE expedition_team(expedition_id INTEGER REFERENCES expeditions,monster_id INTEGER REFERENCES monsters,PRIMARY KEY(expedition_id,monster_id));
CREATE VIEW monster_catalog AS SELECT m.id,m.nickname,s.name,s.type,s.rarity,m.health,s.attack,s.defense,s.speed FROM monsters m JOIN species s ON s.id=m.species_id;
