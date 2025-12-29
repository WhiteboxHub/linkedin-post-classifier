#!/usr/bin/env bash

set -u

echo "Detecting project name..."
PROJECT_NAME="${COMPOSE_PROJECT_NAME:-$(basename "$PWD")}"
echo "Project: $PROJECT_NAME"
echo

echo "Bringing down docker compose stack..."
docker compose down
echo

echo "Collecting images from compose file..."
mapfile -t IMAGES < <(docker compose config --images 2>/dev/null | sort -u)

if [ ${#IMAGES[@]} -eq 0 ]; then
  echo "No images found in compose file."
else
  echo "Images referenced by this compose file:"
  i=1
  for img in "${IMAGES[@]}"; do
    echo "  $i) $img"
    ((i++))
  done
  echo "  0) Skip image deletion"
  echo

  while true; do
    read -rp "Select a number to delete the image (0 to skip): " CHOICE
    if [[ "$CHOICE" =~ ^[0-9]+$ ]] && [ "$CHOICE" -ge 1 ] && [ "$CHOICE" -le "${#IMAGES[@]}" ]; then
      IDX=$((CHOICE-1))
      echo "Deleting image: ${IMAGES[$IDX]}"
      docker rmi "${IMAGES[$IDX]}"
      break
    elif [ "$CHOICE" = "0" ]; then
      echo "Skipping image deletion."
      break
    else
      echo "Invalid choice — try again."
    fi
  done
fi

while true; do

    echo
    echo "Finding volumes created for this compose project..."
    mapfile -t VOLUMES < <(docker volume ls -q | grep -E "^${PROJECT_NAME}_" || true)

    if [ ${#VOLUMES[@]} -eq 0 ]; then
    echo "No project volumes found."
    else
    echo "Project volumes:"
    i=1
    for vol in "${VOLUMES[@]}"; do
        echo "  $i) $vol"
        ((i++))
    done
    echo "  0) Skip volume deletion"
    echo

        read -rp "Select a number to delete the volume (0 to skip): " VCHOICE
        if [[ "$VCHOICE" =~ ^[0-9]+$ ]] && [ "$VCHOICE" -ge 1 ] && [ "$VCHOICE" -le "${#VOLUMES[@]}" ]; then
        VIDX=$((VCHOICE-1))
        echo "Deleting volume: ${VOLUMES[$VIDX]}"
        docker volume rm "${VOLUMES[$VIDX]}"
        elif [ "$VCHOICE" = "0" ]; then
        echo "Skipping volume deletion."
        break
        else
        echo "Invalid choice — try again."
        fi
    fi
done

echo
echo "Done."
