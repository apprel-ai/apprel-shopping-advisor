#!/bin/bash
set -e  # Exit immediately if a command exits with a non-zero status

# Variables
ACR_NAME="apprelacrgpu"
IMAGE_NAME="apprel-kip"
TAG="v1.$(date +%Y%m%d.%H%M)"  # Dynamic tag with date and time  # TODO: adjust versioning as needed
SOURCE_LOCATION="."  # Current directory containing your Dockerfile. TODO: give parent dir if needed.

echo "🚀 Starting build process for $IMAGE_NAME:$TAG"

# Check if Azure CLI is installed
if ! command -v az &> /dev/null; then
    echo "❌ Azure CLI is not installed. Please install it first."
    exit 1
fi

# Login to Azure (uncomment if needed)
echo "🔐 Checking Azure login status..."
az account show &> /dev/null || {
    echo "📝 Not logged in. Please login to Azure..."
    az login
}

# Verify ACR exists
echo "🔍 Verifying Azure Container Registry exists..."
az acr show --name $ACR_NAME &> /dev/null || {
    echo "❌ Azure Container Registry '$ACR_NAME' does not exist."
    exit 1
}

# Build and push directly in ACR
echo "🏗️ Building and pushing Docker image to ACR..."
az acr build \
  --registry $ACR_NAME \
  --image $IMAGE_NAME:$TAG \
  --file Dockerfile \
  $SOURCE_LOCATION

# Check if build was successful
if [ $? -eq 0 ]; then
    echo "✅ Successfully built and pushed $IMAGE_NAME:$TAG to $ACR_NAME.azurecr.io"

    # Tag as latest as well
    echo "🏷️ Tagging image as latest..."
    az acr import \
      --name $ACR_NAME \
      --source $ACR_NAME.azurecr.io/$IMAGE_NAME:$TAG \
      --image $IMAGE_NAME:latest \
      --force

    echo ""
    echo "📋 Summary:"
    echo "   Image: $ACR_NAME.azurecr.io/$IMAGE_NAME:$TAG"
    echo "   Also tagged as: $ACR_NAME.azurecr.io/$IMAGE_NAME:latest"
    echo ""
    echo "To deploy this image, use:"
    echo "az webapp config container set --name YOUR_WEBAPP_NAME --resource-group YOUR_RESOURCE_GROUP --docker-custom-image-name $ACR_NAME.azurecr.io/$IMAGE_NAME:$TAG"
else
    echo "❌ Failed to build and push Docker image."
    exit 1
fi