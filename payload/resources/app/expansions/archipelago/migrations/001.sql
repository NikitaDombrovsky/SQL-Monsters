CREATE TABLE abilities(id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL UNIQUE);
CREATE TABLE species_abilities(
 species_id INTEGER NOT NULL REFERENCES species(id),
 ability_id INTEGER NOT NULL REFERENCES abilities(id),
 PRIMARY KEY(species_id,ability_id));
CREATE TABLE monster_abilities(
 monster_id INTEGER NOT NULL REFERENCES monsters(id),
 ability_id INTEGER NOT NULL REFERENCES abilities(id),
 PRIMARY KEY(monster_id,ability_id));
CREATE TABLE breeding_records(
 child_id INTEGER PRIMARY KEY REFERENCES monsters(id),
 carrier_id INTEGER NOT NULL REFERENCES monsters(id),
 donor_id INTEGER NOT NULL REFERENCES monsters(id),
 inherited_id INTEGER NOT NULL REFERENCES abilities(id),
 UNIQUE(carrier_id,donor_id,inherited_id),
 CHECK(carrier_id<>donor_id AND child_id<>carrier_id AND child_id<>donor_id));
CREATE TABLE expedition_requirements(
 expedition_id INTEGER NOT NULL REFERENCES expeditions(id),
 ability_id INTEGER NOT NULL REFERENCES abilities(id),
 min_members INTEGER NOT NULL CHECK(min_members>0),
 PRIMARY KEY(expedition_id,ability_id));
CREATE TABLE archipelago_progress(mission TEXT PRIMARY KEY NOT NULL);
CREATE TRIGGER archipelago_newborn AFTER INSERT ON monsters BEGIN
 INSERT INTO monster_abilities SELECT NEW.id,ability_id FROM species_abilities WHERE species_id=NEW.species_id;
END;
