#!/bin/bash
set -e

awslocal iam create-role \
  --role-name sqs-role \
  --assume-role-policy-document '{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Effect": "Allow",
        "Principal": {
          "AWS": "arn:aws:iam::000000000000:root"
        },
        "Action": "sts:AssumeRole",
        "Condition": {
          "StringEquals": {
            "sts:ExternalId": "localstack-external-id"
          }
        }
      }
    ]
  }'

awslocal iam put-role-policy \
  --role-name sqs-role \
  --policy-name sqs-permissions \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Effect": "Allow",
        "Action": [
          "sqs:CreateQueue",
          "sqs:SendMessage",
          "sqs:ReceiveMessage"
        ],
        "Resource": "arn:aws:sqs:eu-central-1:000000000000:test-queue"
      }
    ]
  }'