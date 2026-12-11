import argparse
import os
import boto3
from website_generation.photo_album.config import Config
from website_generation.photo_album.photo_album_filesystem import resize_image

bucket_name = 'braedonmcdonaldblogpostassets'
guitar_assets_root = 'images'
guitar_assets = 'guitar'
homepage_assets_root = 'images'
homepage_assets = 'homepage'
blog_assets_root = 'images/posts'
html_posts_root = 'html/posts'

def make_parser():
    parser = argparse.ArgumentParser(
        description='Tool for uploading and restoring blog post assets from digital ocean spaces',
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        '-u', '--upload', action='store_true',
        help='Upload blog post assets to cloud bucket, skipping ones that have already been uploaded'
    )
    group.add_argument(
        '-r', '--restore', action='store_true',
        help='Restore blog post assets stored in the cloud to local dir'
    )
    return parser

def make_client():
    config = Config()
    session = boto3.session.Session()
    return session.client(
        's3',
        region_name='tor1',
        endpoint_url='https://tor1.digitaloceanspaces.com',
        aws_access_key_id=config.api_access_key,
        aws_secret_access_key=config.api_secret_key
    )

def get_asset_keys(client, prefix):
    response = client.list_objects_v2(Bucket=bucket_name, Prefix=prefix)
    if response['KeyCount']:
        video_keys = [video['Key'] for video in response['Contents']]
    return video_keys

def upload_assets_in_dir(client, path, dir):
    print(f'Uploading assets for {dir}')
    assets_path = os.path.join(path, dir)
    non_resized_assets = [asset for asset in os.listdir(assets_path) if '_resized' not in asset]

    for asset in non_resized_assets:
        root, ext = os.path.splitext(asset)
        resized_asset_name = root + '_resized' + ext
        if not os.path.exists(os.path.join(path, dir, resized_asset_name)):
            print(f'    Resizing {asset}')
            resize_image(os.path.join(path, dir), asset)

    try:
        cloud_assets = map(
            lambda x: x['Key'].split('/')[1],
            client.list_objects_v2(Bucket=bucket_name, Prefix=dir)["Contents"]
        )
    except KeyError:
        cloud_assets = []
    local_assets = os.listdir(assets_path)

    if set(local_assets) == set(cloud_assets):
        print('    Nothing to upload')
    else:
        for asset in local_assets:
            asset_path = os.path.join(assets_path, asset)
            if asset not in cloud_assets:
                print(f'    Uploading {asset}')
                client.upload_file(asset_path, bucket_name, f'{dir}/{asset}', ExtraArgs={'ACL': 'public-read'})

def restore_assets_in_dir(client, path, dir):
    print(f'Restoring assets for {dir}...')
    post_assets_dir = os.path.join(path, dir)

    if not os.path.isdir(post_assets_dir):
        os.mkdir(post_assets_dir)

    cloud_asset_keys = get_asset_keys(client, dir)
    for cloud_asset_key in cloud_asset_keys:
        print(f'    Restoring {cloud_asset_key.replace(dir + '/', '')}...')
        client.download_file(bucket_name, cloud_asset_key, f'{blog_assets_root}/{cloud_asset_key}')

def upload():
    client = make_client()
    post_names = [post.replace('.html', '') for post in os.listdir(html_posts_root)]

    for post_name in post_names:
        upload_assets_in_dir(client, blog_assets_root, post_name)

    upload_assets_in_dir(client, homepage_assets_root, homepage_assets)
    upload_assets_in_dir(client, guitar_assets_root, guitar_assets)
    print('Done')

def restore():
    client = make_client()
    post_names = [post.replace('.html', '') for post in os.listdir(html_posts_root)]

    for post_name in post_names:
        restore_assets_in_dir(client, blog_assets_root, post_name)

    restore_assets_in_dir(client, homepage_assets_root, homepage_assets)
    restore_assets_in_dir(client, guitar_assets_root, guitar_assets)
    print('Done')
        

if __name__ == '__main__':
    parser = make_parser()
    args = parser.parse_args()
    if args.upload:
        print('Uploading blog assets...')
        upload()
    if args.restore:
        print('Restoring blog assets...')
        restore()