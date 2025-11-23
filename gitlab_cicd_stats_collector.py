import requests
import csv
import os
from datetime import datetime
import time

class GitLabStatsCollector:
    def __init__(self, base_url, token, output_file="failed_jobs_stats.csv", days_limit=300):
        self.base_url = base_url.rstrip('/')
        self.token = token
        self.output_file = output_file
        self.days_limit = days_limit
        self.session = requests.Session()

        # Set headers with Private Token
        self.session.headers.update({
            'Private-Token': self.token,
            'Content-Type': 'application/json',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

        # Initialize CSV file
        self.init_csv()

    def init_csv(self):
        """Initialize CSV file with headers"""
        if not os.path.exists(self.output_file):
            with open(self.output_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'Job Name',
                    'Stage',
                    'Duration',
                    'Branch',
                    'Author',
                    'Failed Date',
                    'Job ID',
                    'Allow Failure'
                ])

    def append_to_csv(self, data_chunk):
        """Append data chunk to CSV file"""
        with open(self.output_file, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerows(data_chunk)

    def format_duration(self, seconds):
        """Format duration from seconds to HH:MM:SS"""
        if seconds is None:
            return "00:00:00"
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        seconds = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    def should_stop_processing(self, finished_at):
        """Check if processing should stop (older than days_limit)"""
        if not finished_at:
            return False

        try:
            finished_date = datetime.fromisoformat(finished_at.replace('Z', '+00:00'))
            days_ago = (datetime.now().astimezone() - finished_date).days
            return days_ago > self.days_limit
        except:
            return False

    def extract_author_from_path(self, web_path):
        """Extract author name from webPath"""
        if not web_path:
            return None
        return web_path.lstrip('/')

    def parse_job_data(self, job):
        """Parse single job data from GraphQL response"""
        try:
            # Skip jobs with specific names
            job_name = job.get('name')
            if job_name in ['check-symlink', 'security-checker']:
                return None, False

            # Check finish time
            finished_at = job.get('finishedAt')
            if self.should_stop_processing(finished_at):
                return None, True

            # Extract other data
            stage = job.get('stage', {}).get('name')
            duration = self.format_duration(job.get('duration'))
            branch = job.get('refName')

            # Extract author
            author = None
            pipeline_user = job.get('pipeline', {}).get('user', {})
            if pipeline_user:
                author = self.extract_author_from_path(pipeline_user.get('webPath'))

            # Extract job ID
            job_id = None
            job_gid = job.get('id', '')
            if 'gid://gitlab/Ci::Build/' in job_gid:
                job_id = job_gid.split('/')[-1]

            # Format date
            failed_date = None
            if finished_at:
                try:
                    dt = datetime.fromisoformat(finished_at.replace('Z', '+00:00'))
                    failed_date = dt.strftime('%Y-%m-%d')
                except:
                    pass

            allow_failure = job.get('allowFailure', False)

            return {
                'job_name': job_name,
                'stage': stage,
                'duration': duration,
                'branch': branch,
                'author': author,
                'failed_date': failed_date,
                'job_id': job_id,
                'allow_failure': allow_failure
            }, False

        except Exception as e:
            print(f"Error parsing job: {e}")
            return None, False

    def make_graphql_request(self, after_cursor=None):
        """Execute GraphQL request"""
        query = """
query getJobs($fullPath: ID!, $after: String, $first: Int = 30, $statuses: [CiJobStatus!]) {
  project(fullPath: $fullPath) {
    id
    jobs(after: $after, first: $first, statuses: $statuses) {
      pageInfo {
        endCursor
        hasNextPage
        hasPreviousPage
        startCursor
        __typename
      }
      nodes {
        artifacts {
          nodes {
            downloadPath
            fileType
            __typename
          }
          __typename
        }
        allowFailure
        status
        scheduledAt
        manualJob
        triggered
        createdByTag
        detailedStatus {
          id
          detailsPath
          group
          icon
          label
          text
          tooltip
          action {
            id
            buttonTitle
            icon
            method
            path
            title
            __typename
          }
          __typename
        }
        id
        refName
        refPath
        tags
        shortSha
        commitPath
        pipeline {
          id
          path
          user {
            id
            webPath
            avatarUrl
            __typename
          }
          __typename
        }
        stage {
          id
          name
          __typename
        }
        name
        duration
        finishedAt
        coverage
        retryable
        playable
        cancelable
        active
        stuck
        userPermissions {
          readBuild
          readJobArtifacts
          updateBuild
          cancelBuild
          __typename
        }
        __typename
      }
      __typename
    }
    __typename
  }
}
"""

        variables = {
            "first": 30,
            "fullPath": "platform223/backend",
            "statuses": "FAILED"
        }

        if after_cursor:
            variables["after"] = after_cursor

        payload = {
            "operationName": "getJobs",
            "variables": variables,
            "query": query
        }

        try:
            response = self.session.post(
                f"{self.base_url}/api/graphql",
                json=payload,
                verify=False  # Disable SSL verification for internal servers
            )

            if response.status_code == 401:
                print("Error 401: Invalid token or no access")
                return None
            elif response.status_code == 404:
                print("Error 404: API endpoint not found")
                return None

            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            print(f"GraphQL request error: {e}")
            if hasattr(e, 'response') and e.response:
                print(f"Response status: {e.response.status_code}")
                print(f"Response text: {e.response.text[:500]}")
            return None

    def collect_jobs_stats(self):
        """Main method for collecting statistics"""
        after_cursor = None
        data_chunk = []
        chunk_size = 50
        total_jobs = 0
        page_count = 0

        print(f"Starting collection of failed jobs statistics via GitLab GraphQL API...")
        print(f"Using endpoint: {self.base_url}/api/graphql")
        print(f"Collecting data for the last {self.days_limit} days")

        while True:
            page_count += 1
            print(f"\nPage {page_count}. Cursor: {after_cursor}")

            response_data = self.make_graphql_request(after_cursor)

            if not response_data:
                print("Error: failed to get data from API")
                break

            if 'errors' in response_data:
                print(f"GraphQL error: {response_data['errors']}")
                break

            if 'data' not in response_data:
                print(f"Unexpected response from API: {response_data}")
                break

            project_data = response_data['data'].get('project')
            if not project_data:
                print("Error: project not found in response")
                break

            jobs_data = project_data.get('jobs', {})
            jobs = jobs_data.get('nodes', [])
            page_info = jobs_data.get('pageInfo', {})

            print(f"Retrieved {len(jobs)} jobs")

            if not jobs:
                print("No more jobs to process.")
                break

            stop_processing = False
            jobs_processed = 0

            for job in jobs:
                job_data, should_stop = self.parse_job_data(job)

                if should_stop:
                    stop_processing = True
                    break

                if job_data:
                    data_chunk.append([
                        job_data['job_name'],
                        job_data['stage'],
                        job_data['duration'],
                        job_data['branch'],
                        job_data['author'],
                        job_data['failed_date'],
                        job_data['job_id'],
                        job_data['allow_failure']
                    ])
                    jobs_processed += 1

            total_jobs += jobs_processed
            print(f"Processed {jobs_processed} jobs (after filtering)")

            # Write chunk to CSV
            if data_chunk:
                self.append_to_csv(data_chunk)
                print(f"Written {len(data_chunk)} records to CSV")
                data_chunk = []

            if stop_processing:
                print(f"Found jobs older than {self.days_limit} days. Stopping collection.")
                break

            # Check if there's a next page
            if not page_info.get('hasNextPage', False):
                print("Reached last page.")
                break

            after_cursor = page_info.get('endCursor')
            if not after_cursor:
                print("Failed to get cursor for next page.")
                break

            # Pause between requests
            time.sleep(0.3)

        # Write remaining data
        if data_chunk:
            self.append_to_csv(data_chunk)
            print(f"Written remaining {len(data_chunk)} records to CSV")

        print(f"\n=== Statistics collection completed ===")
        print(f"Total pages processed: {page_count}")
        print(f"Total jobs written: {total_jobs}")
        print(f"Data saved to: {self.output_file}")

def main():
    # Configuration
    GITLAB_URL = "http://gitlab.yourdomain.org"
    GITLAB_TOKEN = "<your api-read gitlab token>"  # Replace with your actual token
    OUTPUT_FILE = "failed_jobs_statistics.csv"
    DAYS_LIMIT = 300  # Number of days to analyze

    # Check if token is set
    if GITLAB_TOKEN == "<your api-read gitlab token>":
        print("ERROR: Replace '<your api-read gitlab token>' with your actual GitLab Private Token")
        return

    # Create collector and start collection
    collector = GitLabStatsCollector(
        base_url=GITLAB_URL,
        token=GITLAB_TOKEN,
        output_file=OUTPUT_FILE,
        days_limit=DAYS_LIMIT
    )

    collector.collect_jobs_stats()

if __name__ == "__main__":
    main()