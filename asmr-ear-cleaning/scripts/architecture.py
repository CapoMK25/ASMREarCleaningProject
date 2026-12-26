from diagrams import Diagram, Edge
from diagrams.aws.compute import Fargate, Lambda
from diagrams.aws.network import APIGateway
from diagrams.aws.storage import S3
from diagrams.generic.device import Mobile
from diagrams.programming.language import Python

with Diagram(
    "ASMR Ear Cleaning Architecture",
    filename="aws-architecture",
    show=False,
    direction="TB",
):
    client = Mobile("Phone / Laptop Browser")
    ui = S3("S3 Static Website\n(index.html)")

    api = APIGateway("API Gateway\n(HTTP API)")
    fn = Lambda("Lambda\nFastAPI + Mangum\n256 MB RAM")

    bucket = S3("S3 Bucket\naudio + metadata.json\nmetadata-index.json")

    client >> Edge(label="HTTPS") >> ui
    client >> Edge(label="GET /search, /tracks") >> api
    api >> fn
    fn >> Edge(label="read index (cached)\npresign URLs (1h)") >> bucket

    local_cli = Python("Local CLI Ingestion\n(from Mac)")
    local_cli >> Edge(label="aws s3 sync") >> bucket

    batch = Fargate("Fargate Spot Batch\n(optional, later)")
    batch >> Edge(label="aws s3 sync", style="dashed") >> bucket
