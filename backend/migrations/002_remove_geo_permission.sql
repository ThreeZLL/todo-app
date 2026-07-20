-- Remove the retired geographic-information permission from existing MySQL deployments.
-- Safe to rerun: both DELETE statements are no-ops when the permission is absent.
START TRANSACTION;

DELETE rp
FROM role_permissions AS rp
INNER JOIN permissions AS p ON p.id = rp.permission_id
WHERE p.code = 'geo:view';

DELETE FROM permissions
WHERE code = 'geo:view';

COMMIT;