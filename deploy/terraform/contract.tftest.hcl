mock_provider "aws" {}

run "staging_contract_plan" {
  command = plan

  variables {
    environment                  = "staging"
    region                       = "us-east-1"
    owner                        = "ci"
    expiry_date                  = "2099-01-01"
    database_password_secret_arn = "arn:aws:secretsmanager:us-east-1:000000000000:secret:yani-staging-db"
    backend_image                = "000000000000.dkr.ecr.us-east-1.amazonaws.com/yani/backend@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    frontend_image               = "000000000000.dkr.ecr.us-east-1.amazonaws.com/yani/frontend@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    worker_image                 = "000000000000.dkr.ecr.us-east-1.amazonaws.com/yani/worker@sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
    scheduler_image              = "000000000000.dkr.ecr.us-east-1.amazonaws.com/yani/scheduler@sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
    certificate_arn              = "arn:aws:acm:us-east-1:000000000000:certificate/00000000-0000-0000-0000-000000000000"
  }

  override_data {
    target = data.aws_availability_zones.available
    values = { names = ["us-east-1a", "us-east-1b"] }
  }
}
