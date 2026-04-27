"""Policies module for vault-tui."""

from vault_tui.auth import VaultAuth


class Policies:
    """Policies class for vault-tui"""

    def __init__(self, env):
        self.env = env
        self.client = VaultAuth().get_client(self.env)

    def list_policies(self):
        """show policies"""
        results = self.client.sys.list_policies()['data']['policies']
        return results

    def read_policy(self, policy):
        results = self.client.sys.read_policy(name=policy)['data']['rules']
        return results

    def list_acl_policies(self):
        results = self.client.sys.list_acl_policies()
        return results

    def read_acl_policy(self, policy):
        results = self.client.sys.read_acl_policy(policy)
        return results


