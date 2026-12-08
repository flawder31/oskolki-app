-- Run via sqlite3 CLI or Python; aggregate metrics, no export of user IDs.
SELECT count(*) AS registrations FROM users;
SELECT count(*) AS completed_profiles FROM users WHERE nick IS NOT NULL;
SELECT count(DISTINCT uid) AS active_7d FROM events WHERE event='visit' AND created>=strftime('%s','now','-7 days');
SELECT event AS channel,count(*) AS signups FROM events WHERE event GLOB 'c_*' OR event GLOB 'source_*' GROUP BY event;
SELECT count(*) AS accepted_contacts FROM links WHERE state='accepted';
SELECT count(*) AS qualified_referrals FROM xp WHERE event='referral';
-- D7 exact Moscow-calendar day, cohort with full 7-day observation; ratio among registrations still in database.
WITH cohort AS (SELECT id, date(created,'unixepoch','+3 hours') d FROM users WHERE date(created,'unixepoch','+3 hours')<=date('now','+3 hours','-8 days'))
SELECT d,count(*) AS registrations,sum(EXISTS(SELECT 1 FROM events e WHERE e.uid=cohort.id AND e.event='visit' AND date(e.created,'unixepoch','+3 hours')=date(cohort.d,'+7 days'))) AS returned_d7 FROM cohort GROUP BY d;
