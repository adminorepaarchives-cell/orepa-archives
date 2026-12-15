from django.contrib.auth.tokens import PasswordResetTokenGenerator


class AccountEmailTokenGenerator(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        return f'{super()._make_hash_value(user, timestamp)}{user.email_verifie}'


account_email_token = AccountEmailTokenGenerator()