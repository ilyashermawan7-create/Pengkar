"""Explicit account grants for the requested agreement monitoring controls."""
def can_filter_letters(user):
    return user['role']=='admin' or (user['role'] in ('asrama','ppkpt') and user['username'].casefold() in {'op_asrama','op_asrama1','op_ppkpt'})
def read_only_monitor(user):
    return user['role']=='ppkpt' and can_filter_letters(user)

def can_manage_resident_accounts(user):
    return user['role']=='admin' or (user['role']=='asrama' and user['username'].casefold() in {'op_asrama','op_asrama1'})
