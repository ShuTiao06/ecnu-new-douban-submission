-- PostgreSQL 14+; all business data resides in PostgreSQL.
BEGIN;
CREATE TABLE app_user (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 username varchar(50) NOT NULL UNIQUE,
 password_hash text NOT NULL,
 nickname varchar(100) NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE work (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 source_url text UNIQUE,
 title text NOT NULL,
 release_year integer CHECK (release_year BETWEEN 1800 AND 2100),
 creator text NOT NULL,
 synopsis text NOT NULL DEFAULT '',
 source_rating numeric(3,1) CHECK (source_rating BETWEEN 0 AND 10),
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE source_comment (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 work_id bigint NOT NULL REFERENCES work(id) ON DELETE CASCADE,
 content text NOT NULL,
 UNIQUE(work_id, content)
);
CREATE TABLE tag (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL UNIQUE);
CREATE TABLE work_tag (
 work_id bigint NOT NULL REFERENCES work(id) ON DELETE CASCADE,
 tag_id bigint NOT NULL REFERENCES tag(id) ON DELETE CASCADE,
 PRIMARY KEY (work_id, tag_id)
);
CREATE TABLE review (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 user_id bigint NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 work_id bigint NOT NULL REFERENCES work(id) ON DELETE CASCADE,
 rating smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),
 content text NOT NULL DEFAULT '',
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE (user_id, work_id)
);
CREATE TABLE work_status (
 user_id bigint NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 work_id bigint NOT NULL REFERENCES work(id) ON DELETE CASCADE,
 status text NOT NULL CHECK (status IN ('want', 'doing', 'done')),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (user_id, work_id)
);
CREATE TABLE collection (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 owner_id bigint NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 title text NOT NULL,
 description text NOT NULL DEFAULT '',
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE collection_item (
 collection_id bigint NOT NULL REFERENCES collection(id) ON DELETE CASCADE,
 work_id bigint NOT NULL REFERENCES work(id) ON DELETE CASCADE,
 recommendation text NOT NULL DEFAULT '',
 added_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (collection_id, work_id)
);
CREATE TABLE review_like (
 user_id bigint NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 review_id bigint NOT NULL REFERENCES review(id) ON DELETE CASCADE,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (user_id, review_id)
);
CREATE TABLE user_follow (
 follower_id bigint NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 followed_id bigint NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (follower_id, followed_id),
 CHECK (follower_id <> followed_id)
);
CREATE INDEX work_title_idx ON work (title);
CREATE INDEX work_tag_tag_idx ON work_tag (tag_id, work_id);
CREATE INDEX review_work_idx ON review (work_id);
CREATE INDEX review_user_recent_idx ON review (user_id, created_at DESC);
CREATE INDEX collection_owner_idx ON collection (owner_id);
CREATE INDEX review_like_review_idx ON review_like (review_id);
CREATE INDEX follow_followed_idx ON user_follow (followed_id);
CREATE VIEW work_rating_stats AS
 SELECT w.id AS work_id, count(r.id) AS rating_count,
        avg(r.rating)::numeric(4,2) AS average_rating,
        count(*) FILTER (WHERE r.rating = 1) AS stars_1,
        count(*) FILTER (WHERE r.rating = 2) AS stars_2,
        count(*) FILTER (WHERE r.rating = 3) AS stars_3,
        count(*) FILTER (WHERE r.rating = 4) AS stars_4,
        count(*) FILTER (WHERE r.rating = 5) AS stars_5
 FROM work w LEFT JOIN review r ON r.work_id = w.id GROUP BY w.id;
COMMIT;
