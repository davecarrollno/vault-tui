"""KVv2 class for vault-tui"""

import json
import hvac
from hvac import exceptions

from vault_tui.auth import VaultAuth
from vault_tui.exceptions import MOUNT_NOT_FOUND
from vault_tui.indexer import Indexer
from vault_tui.logger import log


class Kv2:
    """class responsible for Vault interactions"""
    def __init__(self, env, path, mount):
        self.env = env
        self.path = path
        self.mount = mount
        self.history = []
        self.kv_version = None

        self.client = VaultAuth().get_client(self.env)

    def get_secret_list(self, selection):
        """Handle queries to Vault"""
        if selection.endswith('/'):
            try:
                results = self.get_paths(selection)
            except exceptions.Forbidden:
                return "Forbidden"
            if results is None:
                return MOUNT_NOT_FOUND
            try:
                key_list = results['data']['keys']
                return key_list
            except (TypeError, KeyError):
                log.error("Unexpected list response for path %s", selection)
                return MOUNT_NOT_FOUND
        else:
            try:
                selection = selection.replace(self.mount, '', 1)
                value = self.client.secrets.kv.v2.read_secret_version(mount_point=self.mount,
                    path=selection, raise_on_deleted_version=False)
                return json.dumps(value['data']['data'], indent=4)
            except exceptions.InvalidPath:
                log.error("selected KVv1 secret from KVv2 class")
                value = self.client.read(selection)
                return json.dumps(value['data']['data'], indent=4)

    def get_paths(self, key):
        """mount selector based upon path request"""
        secret_engine = key.replace(self.mount, '', 1)
        try:
            return self.client.secrets.kv.v2.list_secrets(mount_point=self.mount,
                path=secret_engine)
        except hvac.exceptions.InvalidPath:
            pass

    def write_secret(self, path, secret):
        """write secret to vault"""
        edit_path = path.split('/',1)[1]
        self.client.secrets.kv.v2.configure(
            max_versions=10,
            mount_point=self.mount,
        )
        try:
            self.client.secrets.kv.v2.create_or_update_secret(path=edit_path,
                secret=dict(secret),mount_point=self.mount)
        except Exception as err:
            log.error("Error writing secret: %s", err)

    def delete_secret(self, secret):
        """delete secret from vault"""
        path = secret.split("/", 1)[1]
        log.info("Deleting %s", secret)
        try:
            self.client.secrets.kv.v2.delete_metadata_and_all_versions(
                path=path, mount_point=self.mount
            )
            return
        except exceptions.Forbidden:
            # DELETE .../metadata/... needs delete on the metadata path; many policies
            # only grant delete on .../data/.... Fall back to removing version data.
            log.info(
                "Metadata delete not permitted for %s; removing versions instead",
                secret,
            )
        except Exception as err:
            log.error("Exception thrown deleting %s %s", secret, err)
            return

        try:
            meta = self.client.secrets.kv.v2.read_secret_metadata(
                path=path, mount_point=self.mount
            )
        except Exception as err:
            log.error("Could not read metadata for %s: %s", secret, err)
            return

        versions = meta.get("data", {}).get("versions") or {}
        version_nums = sorted(int(v) for v in versions)
        if not version_nums:
            return

        try:
            self.client.secrets.kv.v2.destroy_secret_versions(
                path=path, versions=version_nums, mount_point=self.mount
            )
            return
        except exceptions.Forbidden:
            log.info(
                "Destroy not permitted for %s; soft-deleting all versions",
                secret,
            )
        except Exception as err:
            log.error("Error destroying versions for %s: %s", secret, err)
            return

        try:
            self.client.secrets.kv.v2.delete_secret_versions(
                path=path, versions=version_nums, mount_point=self.mount
            )
        except Exception as err:
            log.error("Exception thrown deleting %s %s", secret, err)

    def get_secret_metadata(self, secret, version=None):
        """get secret metadata and return current version"""
        secret = secret.split('/',1)[1]
        return self.client.secrets.kv.v2.read_secret_version(mount_point=self.mount,
            path=secret, version=version, raise_on_deleted_version=False)

    def rollback_secret(self, secret, version):
        """rollback a versioned secret"""
        rb_secret_data = self.get_secret_metadata(secret, version=version)
        try:
            self.write_secret(secret, rb_secret_data["data"]["data"])
        except Exception as err:
            log.error("Error thrown rolling back secret %s. Error: %s", (secret,err))

    def search_vault(self, query):
        """search vault cache if present"""
        search_results = []
        for k in Indexer.INDEX_CACHE:
            if query in k:
                search_results.append(k)
        return search_results
