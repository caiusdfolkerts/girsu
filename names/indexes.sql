CREATE INDEX by_source ON occurrence(source,line,start);
CREATE INDEX by_status ON occurrence(category,status,method);
CREATE INDEX by_name ON occurrence(name_key);
CREATE INDEX by_spelling ON occurrence(spelling);
CREATE UNIQUE INDEX one_mention ON occurrence(target) WHERE target IS NOT NULL;
CREATE INDEX by_analysis ON reading(analysis,occurrence);
CREATE INDEX by_target ON anchor(target);
CREATE INDEX by_role ON accounting(role,kind);
CREATE INDEX by_entry ON accounting(source,entry);
