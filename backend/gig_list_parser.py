import csv
from urllib.parse import urlsplit, parse_qs, urlencode
from bs4 import BeautifulSoup
import requests as req


class GigListParser():
    def get_csv_url(self):
        # The blog embeds a published Google Sheet; derive its CSV export URL from the iframe
        resp = req.request(method='GET', url="https://mytrueintent.blogspot.com")
        soup = BeautifulSoup(resp.text, 'html.parser')
        sheet_url = urlsplit(soup.select_one('.entry-content iframe')['src'])
        gid = parse_qs(sheet_url.query)['gid'][0]
        return sheet_url._replace(
            path=sheet_url.path.replace('/pubhtml', '/pub'),
            query=urlencode({'gid': gid, 'single': 'true', 'output': 'csv'})
        ).geturl()

    def get_gig_list(self):
        resp = req.request(method='GET', url=self.get_csv_url())
        rows = csv.DictReader(resp.content.decode('utf-8').splitlines())

        return [{
            'date': row['Date'].strip(),
            'status': row['Note'].strip(),
            'artist': row['Artist'].strip(),
            'venue': row['Venue'].strip()
        } for row in rows]
