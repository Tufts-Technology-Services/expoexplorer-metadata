from smb.SMBConnection import SMBConnection
import os
# There will be some mechanism to capture userID, password, client_machine_name, server_name and server_ip
# client_machine_name can be an arbitary ASCII string
# server_name should match the remote machine name, or else the connection will be rejected
from smb.smb_structs import OperationFailure


class FileShareHandler:
    """
    utility for working with windows shares from python

    usage:

    fsh = FileShareHandler(userID=userID, password=password, server_name=server_name, share=share)
    try:
        fsh.connect()
        fsh.write_file('Zhou_Katherine_MCM591_Fall2017_Winner.pdf', '/Posters/GIS Posters/2017-2018/script_testing',
                       'Zhou_Katherine_MCM591_Fall2017.pdf', make_dirs=True, overwrite=True)
    finally:
        fsh.close()

    """
    def __init__(self, userID=None, password=None, server_name=None, share=None):
        """
        :param userID:
        :param password:
        :param server_name:
        :param share:
        """
        if userID is None or password is None or server_name is None or share is None:
            raise Exception('required argument missing')
        self.share = share
        self.server_name = server_name
        client_machine_name = 'PYTHON_SCRIPT'
        self.conn = SMBConnection(userID, password, client_machine_name, self.server_name, use_ntlm_v2=True)
        self.connected = False

    def connect(self):
        self.connected = self.conn.connect(self.server_name, 139)
        assert self.connected

    def close(self):
        self.conn.close()
        self.connected = False

    def make_dirs(self, path):
        if not self.connected:
            raise Exception('must connect to share first')
        path_parts = path.split('/')
        # if there is a leading slash, the first element will be an empty string
        if len(path_parts[0]) == 0:
            path_parts.pop(0)

        curr_path = '/'

        for p in path_parts:
            new_path = os.path.join(curr_path, p)
            if not self.dir_exists(new_path):
                print('should make dir {}'.format(new_path))
                self.conn.createDirectory(self.share, new_path)

            curr_path = new_path

    def write_file(self, source, target_dir, filename, make_dirs=False, overwrite=False):
        # require a connection (doesn't guarantee that the connection is still good)
        if not self.connected:
            raise Exception('must connect to share first')

        # require that the source file exists and is a file
        if not os.path.exists(source) or not os.path.isfile(source):
            raise Exception('source file is invalid')

        # check to see if target directory exists, optionally create missing ancestors
        if not self.dir_exists(target_dir):
            if make_dirs:
                self.make_dirs(target_dir)
            else:
                raise Exception("Path doesn't exist. Set 'make_dirs' to True to create.")

        # raise an exception if the file exists and 'overwrite' is False
        if self.file_exists(filename, target_dir):
            if not overwrite:
                raise Exception("File exists. Set 'overwrite' to True to overwrite.")

        # write the source file to the share
        if type(source) is str:
            with open(source, 'rb') as f:
                self.conn.storeFile(self.share, os.path.join(target_dir, filename), f)
        else:
            self.conn.storeFile(self.share, os.path.join(target_dir, filename), source)

    def dir_exists(self, dir_name):
        if not self.connected:
            raise Exception('must connect to share first')
        dir_parent_list = dir_name.split('/')
        last_member = dir_parent_list.pop()
        # handle trailing slash
        if len(last_member) == 0:
            last_member = dir_parent_list.pop()

        try:
            listing = self.list_files('/'.join(dir_parent_list))

            return last_member in listing['dirs']
        except OperationFailure as e:
            return False

    def file_exists(self, file_name, dir_name):
        if not self.connected:
            raise Exception('must connect to share first')
        listing = self.list_files(dir_name)
        return file_name in listing['files']

    def list_files(self, path, verbose=False):
        if not self.connected:
            raise Exception('must connect to share first')
        listing = {'dirs': [], 'files': []}

        response = self.conn.listPath(self.share, path)  # obtain a list of shares

        if verbose:
            print('Files on: ' + self.server_name)
        for i in range(len(response)):  # iterate through the list of shares
            if response[i].isDirectory:
                if verbose:
                    print("  Dir[", i, "] =", response[i].filename)
                listing['dirs'].append(response[i].filename)
            else:
                if verbose:
                    print("  File[", i, "] =", response[i].filename)
                listing['files'].append(response[i].filename)

        return listing


def transfer_test_nodirs(userID, password):

    server_name = 'rstore2.tufts.ad.tufts.edu'
    share = 'gisprojects$'

    fsh = FileShareHandler(userID=userID, password=password, server_name=server_name, share=share)
    try:
        fsh.connect()
        fsh.write_file('Zhou_Katherine_MCM591_Fall2017_Winner.pdf', '/Posters/GIS Posters/2017-2018/script_testing/',
                       'Zhou_Katherine_MCM591_Fall2017.pdf', make_dirs=False, overwrite=False)
    finally:
        fsh.close()


def transfer_test_dirs(userID, password):

    server_name = 'rstore2.tufts.ad.tufts.edu'
    share = 'gisprojects$'

    fsh = FileShareHandler(userID=userID, password=password, server_name=server_name, share=share)
    try:
        fsh.connect()
        fsh.write_file('Zhou_Katherine_MCM591_Fall2017_Winner.pdf', '/Posters/GIS Posters/2017-2018/script_testing',
                       'Zhou_Katherine_MCM591_Fall2017.pdf', make_dirs=True, overwrite=False)
    finally:
        fsh.close()


def transfer_test_ow(userID, password):

    server_name = 'rstore2.tufts.ad.tufts.edu'
    share = 'gisprojects$'

    fsh = FileShareHandler(userID=userID, password=password, server_name=server_name, share=share)
    try:
        fsh.connect()
        fsh.write_file('Zhou_Katherine_MCM591_Fall2017_Winner.pdf', '/Posters/GIS Posters/2017-2018/script_testing',
                       'Zhou_Katherine_MCM591_Fall2017.pdf', make_dirs=True, overwrite=True)
    finally:
        fsh.close()
